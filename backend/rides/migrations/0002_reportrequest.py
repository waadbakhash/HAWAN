# Generated manually for ReportRequest model

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0007_passwordresettoken'),
        ('rides', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='ReportRequest',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('report_type', models.CharField(choices=[('driver_rides', 'تقرير رحلات السائقين'), ('revenue', 'تقرير الإيرادات'), ('performance', 'تقرير الأداء'), ('comprehensive', 'تقرير شامل')], max_length=20, verbose_name='نوع التقرير')),
                ('requested_at', models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الطلب')),
                ('status', models.CharField(choices=[('pending', 'قيد المعالجة'), ('completed', 'مكتمل'), ('failed', 'فشل')], default='pending', max_length=20, verbose_name='الحالة')),
                ('file_path', models.CharField(blank=True, max_length=500, null=True, verbose_name='مسار الملف')),
                ('error_message', models.TextField(blank=True, null=True, verbose_name='رسالة الخطأ')),
                ('requested_by', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to='accounts.customuser', verbose_name='طلب بواسطة')),
            ],
            options={
                'verbose_name': 'طلب تقرير',
                'verbose_name_plural': 'طلبات التقارير',
                'ordering': ['-requested_at'],
            },
        ),
    ]

