"""Farm cashbook. All reads and mutations are scoped to the authenticated owner."""
from decimal import Decimal
from django import forms
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django_ratelimit.decorators import ratelimit
from .models import Farm, LedgerEntry
from .workspace import authenticated, body, error
from .ledger_core import CATEGORIES, summarize

class EntryForm(forms.Form):
    date = forms.DateField(input_formats=['%Y-%m-%d'])
    kind = forms.ChoiceField(choices=[(x,x) for x in CATEGORIES])
    category = forms.CharField(max_length=24)
    amount = forms.DecimalField(min_value=Decimal("0.01"), max_digits=12, decimal_places=2)
    note = forms.CharField(max_length=200, required=False)
    def clean(self):
        data = super().clean()
        if data.get('category') not in CATEGORIES.get(data.get('kind'),()):
            self.add_error('category','Invalid category for this transaction type.')
        if data.get('date') and data['date'] > timezone.localdate():
            self.add_error('date','Actual transactions cannot be future-dated.')
        return data

class PeriodForm(forms.Form):
    start = forms.DateField(required=False,input_formats=['%Y-%m-%d'])
    end = forms.DateField(required=False,input_formats=['%Y-%m-%d'])
    def clean(self):
        d=super().clean()
        if d.get('start') and d.get('end') and d['start']>d['end']: raise forms.ValidationError('Invalid date range.')
        return d

def entry_data(e):
    return {'id':e.pk,'date':e.date.isoformat(),'kind':e.kind,'category':e.category,'amount':format(e.amount,'.2f'),'note':e.note}

@require_http_methods(['GET','POST'])
@authenticated
@ratelimit(key='user',rate='60/m',method=['GET','POST'],block=False)
def entries(request,farm_id):
    if getattr(request,'limited',False): return error('Too many ledger requests.',429)
    if request.method=='POST':
        form=EntryForm(body(request))
        if not form.is_valid(): return error('Invalid transaction: '+', '.join(form.errors.keys()))
        with transaction.atomic():
            farm=Farm.objects.select_for_update().filter(pk=farm_id,owner=request.user).first()
            if farm is None: return error('Farm not found.',404)
            if farm.ledger_entries.count()>=2000: return error('Ledger limit reached (2,000 entries per field). Export records before removing any.',409)
            return JsonResponse(entry_data(farm.ledger_entries.create(**form.cleaned_data)),status=201)
    farm=Farm.objects.filter(pk=farm_id,owner=request.user).first()
    if farm is None: return error('Farm not found.',404)
    period=PeriodForm(request.GET)
    if not period.is_valid(): return error('Invalid date range.')
    qs=farm.ledger_entries.all()
    if period.cleaned_data['start']: qs=qs.filter(date__gte=period.cleaned_data['start'])
    if period.cleaned_data['end']: qs=qs.filter(date__lte=period.cleaned_data['end'])
    rows=[entry_data(e) for e in qs.order_by('-date','-id')]
    return JsonResponse({'entries':rows,**summarize(rows),'currency':'INR'})

@require_http_methods(['POST'])
@authenticated
@ratelimit(key='user',rate='30/m',method='POST',block=False)
def delete_entry(request,entry_id):
    if getattr(request,'limited',False): return error('Too many ledger requests.',429)
    count,_=LedgerEntry.objects.filter(pk=entry_id,farm__owner=request.user).delete()
    return JsonResponse({'ok':True}) if count else error('Transaction not found.',404)
