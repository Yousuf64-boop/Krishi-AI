"""Authenticated farm workspace; session cookies + CSRF; ownership scoped queries."""
import json
from functools import wraps
from decimal import Decimal
from django import forms
from django.contrib.auth import authenticate, login, logout, get_user_model, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction, connection
from django.db.models.deletion import ProtectedError
from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from django_ratelimit.decorators import ratelimit
from .models import Farm, FarmTask, Recommendation, FarmerProfile

User = get_user_model()
def error(message, status=400): return JsonResponse({'error': message}, status=status)
def body(request):
    try:
        data = json.loads(request.body)
        if isinstance(data, dict): return data
    except (ValueError, UnicodeDecodeError): pass
    return {}
def authenticated(fn):
    @wraps(fn)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated: return error('Sign in required.', 401)
        return fn(request, *args, **kwargs)
    return wrapped

def user_data(user):
    return {'id': str(user.pk), 'name': user.first_name, 'email': user.email, 'phone': getattr(getattr(user, 'farmerprofile', None), 'phone', '')}

@ensure_csrf_cookie
@require_http_methods(['GET'])
def csrf(request): return JsonResponse({'ok': True})

class LoginForm(forms.Form):
    email = forms.EmailField(max_length=150)
    password = forms.CharField(max_length=256, strip=False)

class RegisterForm(LoginForm):
    name = forms.CharField(min_length=2, max_length=100)
    phone = forms.CharField(max_length=30, required=False)

@require_http_methods(['POST'])
@ratelimit(key='ip', rate='10/m', method='POST', block=False)
def sign_in(request):
    if getattr(request, 'limited', False): return error('Too many attempts.', 429)
    form = LoginForm(body(request))
    if not form.is_valid(): return error('Invalid email or password.', 401)
    d = form.cleaned_data
    user = authenticate(request, username=d['email'].lower(), password=d['password'])
    if user is None: return error('Invalid email or password.', 401)
    login(request, user)
    return JsonResponse({'user': user_data(user)})

@require_http_methods(['POST'])
@ratelimit(key='ip', rate='5/m', method='POST', block=False)
def register(request):
    if getattr(request, 'limited', False): return error('Too many attempts.', 429)
    form = RegisterForm(body(request))
    if not form.is_valid(): return error('Enter a valid name, email and password.')
    d = form.cleaned_data; email = d['email'].lower()
    user = User(username=email, email=email, first_name=d['name'])
    try: validate_password(d['password'], user)
    except ValidationError as exc: return error(' '.join(exc.messages))
    try:
        with transaction.atomic():
            user.set_password(d['password']); user.save()
            FarmerProfile.objects.create(user=user, phone=d['phone'])
    except IntegrityError: return error('Unable to register with this email.', 409)
    login(request, user)
    return JsonResponse({'user': user_data(user)}, status=201)

@require_http_methods(['POST'])
def sign_out(request):
    logout(request); return JsonResponse({'ok': True})

@require_http_methods(['GET', 'POST'])
@authenticated
def me(request):
    if request.method == 'POST':
        form = forms.Form(body(request)); form.fields = {'name': forms.CharField(min_length=2,max_length=100), 'phone': forms.CharField(max_length=30,required=False)}
        if not form.is_valid(): return error('Invalid profile.')
        with transaction.atomic():
            request.user.first_name = form.cleaned_data['name']; request.user.save(update_fields=['first_name'])
            FarmerProfile.objects.update_or_create(user=request.user, defaults={'phone': form.cleaned_data['phone']})
    return JsonResponse({'user': user_data(request.user)})

class FarmForm(forms.Form):
    name = forms.CharField(max_length=100)
    area = forms.DecimalField(min_value=Decimal("0.01"), max_value=1000000, max_digits=10, decimal_places=2)
    latitude = forms.FloatField(min_value=-90, max_value=90)
    longitude = forms.FloatField(min_value=-180, max_value=180)
class TaskForm(forms.Form):
    title = forms.CharField(max_length=160)
    due = forms.DateField(input_formats=['%Y-%m-%d'])

def task_data(t): return {'id': t.pk, 'title': t.title, 'due': t.due.isoformat(), 'done': t.done}
def farm_data(f): return {'id':f.pk,'name':f.name,'area':float(f.area),'latitude':f.latitude,'longitude':f.longitude,'tasks':[task_data(t) for t in f.tasks.all()]}

@require_http_methods(['GET','POST'])
@authenticated
def farms(request):
    qs = Farm.objects.filter(owner=request.user)
    if request.method == 'GET': return JsonResponse([farm_data(f) for f in qs.order_by('-id').prefetch_related('tasks')[:100]], safe=False)
    form = FarmForm(body(request))
    if not form.is_valid(): return error('Invalid farm details: '+', '.join(form.errors.keys()))
    if qs.count() >= 100: return error('Farm limit reached.', 409)
    return JsonResponse(farm_data(qs.create(owner=request.user, **form.cleaned_data)), status=201)

@require_http_methods(['POST'])
@authenticated
def farm_delete(request, farm_id):
    try:
        count,_ = Farm.objects.filter(owner=request.user, pk=farm_id).delete()
    except ProtectedError:
        return error('This field has financial records. Export them and remove the entries before deleting the field.',409)
    return JsonResponse({'ok': True}) if count else error('Farm not found.',404)

@require_http_methods(['POST'])
@authenticated
def tasks(request, farm_id):
    farm = Farm.objects.filter(pk=farm_id,owner=request.user).first()
    if farm is None: return error('Farm not found.',404)
    form = TaskForm(body(request))
    if not form.is_valid(): return error('Enter a task and valid due date.')
    if farm.tasks.count() >= 200: return error('Task limit reached.',409)
    return JsonResponse(task_data(farm.tasks.create(**form.cleaned_data)),status=201)

@require_http_methods(['POST'])
@authenticated
def task_update(request, task_id):
    task = FarmTask.objects.filter(pk=task_id,farm__owner=request.user).first()
    if not task: return error('Task not found.',404)
    d = body(request)
    if d.get('delete') is True: task.delete(); return JsonResponse({'ok':True})
    if not isinstance(d.get('done'),bool): return error('done must be boolean.')
    task.done = d['done']; task.save(update_fields=['done'])
    return JsonResponse(task_data(task))

@require_http_methods(['GET'])
@authenticated
def history(request):
    rows = Recommendation.objects.filter(owner=request.user).order_by('-id')[:100]
    return JsonResponse([{'id':r.id,'inputs':r.inputs,'results':r.results,'model_version':r.model_version,'created_at':r.created_at.isoformat()} for r in rows],safe=False)

@require_http_methods(['GET'])
def ready(request):
    from . import views
    try:
        with connection.cursor() as c: c.execute('SELECT 1'); c.fetchone()
        cache.set('readiness',1,10)
        if cache.get('readiness') != 1 or views.model is None or views.encoder is None: raise RuntimeError()
    except Exception: return error('Service not ready.',503)
    return JsonResponse({'status':'ready'})

@require_http_methods(['POST'])
@authenticated
def assistant(request):
    q = body(request).get('question','')
    if not isinstance(q,str) or not 1 <= len(q.strip()) <= 500: return error('Enter a question (1–500 characters).')
    q = q.lower()
    if any(x in q for x in ['rain','weather','irrigat']): answer='Check the Weather panel for available conditions. Use a local forecast and measured soil moisture before irrigating; simulated values are not suitable for scheduling irrigation.'
    elif any(x in q for x in ['soil','fertiliz','npk']): answer='Obtain a soil test for N, P, K and pH. Use local agronomist advice for fertilizer selection and dosage; map-derived estimates cannot replace a laboratory test.'
    elif any(x in q for x in ['disease','pest','leaf']): answer='Inspect both sides of leaves, record symptoms and contact a local agricultural extension expert. The Disease Detection panel can suggest likely supported leaf conditions, but its predictions are not a definitive diagnosis.'
    elif any(x in q for x in ['price','market','profit']): answer='Use the Farm Workspace profit planner with actual local selling prices, expected yield and costs. Review dated market observations and keep actual transactions in the Farm Ledger; recorded cash flow is not a forecast.'
    else: answer='Use Crop Recommendation with measured NPK, pH, temperature, humidity and appropriate rainfall inputs. The model ranks 22 crops; compare local season, water access and agronomist advice before planting.'
    return JsonResponse({'answer':answer,'source':'rule-based guidance'})

@require_http_methods(['POST'])
@authenticated
@ratelimit(key='user',rate='5/m',method='POST',block=False)
def change_password(request):
    if getattr(request,'limited',False): return error('Too many attempts.',429)
    form=forms.Form(body(request)); form.fields={k:forms.CharField(max_length=256,strip=False) for k in ('current_password','new_password')}
    if not form.is_valid(): return error('Enter both passwords.')
    d=form.cleaned_data
    if not request.user.check_password(d['current_password']): return error('Current password is incorrect.',400)
    try: validate_password(d['new_password'],request.user)
    except ValidationError as exc: return error(' '.join(exc.messages))
    request.user.set_password(d['new_password']); request.user.save(update_fields=['password'])
    update_session_auth_hash(request,request.user)
    return JsonResponse({'ok':True})
