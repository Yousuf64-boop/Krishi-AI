from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [('predictor','0002_diseasescan')]
    operations = [migrations.CreateModel(name='LedgerEntry', fields=[
        ('id',models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
        ('date',models.DateField()), ('kind',models.CharField(choices=[('income','Income'),('expense','Expense')], max_length=7)),
        ('category',models.CharField(max_length=24)), ('amount',models.DecimalField(max_digits=12, decimal_places=2)),
        ('note',models.CharField(blank=True,max_length=200)), ('created_at',models.DateTimeField(auto_now_add=True)),
        ('farm',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name='ledger_entries',to='predictor.farm')),
    ], options={'indexes':[models.Index(fields=['farm','date'],name='ledger_farm_date_idx')], 'constraints':[models.CheckConstraint(condition=models.Q(amount__gt=0),name='ledger_amount_positive'),models.CheckConstraint(condition=models.Q(kind__in=['income','expense']),name='ledger_kind_valid')]})]
