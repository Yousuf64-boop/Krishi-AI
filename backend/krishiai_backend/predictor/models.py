from django.conf import settings
from django.db import models

class Farm(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='farms')
    name = models.CharField(max_length=100)
    area = models.DecimalField(max_digits=10, decimal_places=2)
    latitude = models.FloatField()
    longitude = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)

class FarmTask(models.Model):
    farm = models.ForeignKey(Farm, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=160)
    due = models.DateField()
    done = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

class Recommendation(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='recommendations')
    inputs = models.JSONField()
    results = models.JSONField()
    model_version = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

class FarmerProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    phone = models.CharField(max_length=30, blank=True)

class DiseaseScan(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='disease_scans')
    result = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

class LedgerEntry(models.Model):
    farm = models.ForeignKey(Farm, on_delete=models.PROTECT, related_name='ledger_entries')
    date = models.DateField()
    kind = models.CharField(max_length=7, choices=[('income','Income'),('expense','Expense')])
    category = models.CharField(max_length=24)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['farm','date'], name='ledger_farm_date_idx')]
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name='ledger_amount_positive'), models.CheckConstraint(condition=models.Q(kind__in=['income','expense']), name='ledger_kind_valid')]
