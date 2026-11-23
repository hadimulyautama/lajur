"""Read-only 30-day resource envelope; does not query or modify Railway."""
from decimal import Decimal
import json

# Railway published resource rates, not a live bill or a cost cap.
def maximum_30_day_usage(cpu=Decimal('0.5'), memory_gb=Decimal('0.5'), disk_gb=Decimal('5')):
    if any(type(value) is not Decimal or value < 0 for value in (cpu,memory_gb,disk_gb)):
        raise ValueError('nonnegative Decimal values required')
    return cpu*Decimal('20')+memory_gb*Decimal('10')+disk_gb*Decimal('0.15')


def plan():
    return {'mode':'REVIEW_ONLY_NO_ACTION',
      'project_id':'5518c07b-e1c9-4876-ae5c-89ac304ca476',
      'environment_id':'d88245f4-e0cc-4040-83ea-4ea6406ff50b',
      'existing_beta_service_id':'f5691230-a590-4b31-aa3a-374a4d10633c',
      'desired_database':'new private PostgreSQL 18.7; one replica; 5 GB volume',
      'cpu_limit_vcpu':'0.5','memory_limit_gb':'0.5',
      'maximum_30_day_resource_usd':str(maximum_30_day_usage()),
      'excludes':'tax, egress, other services and workspace usage; volume billed on use',
      'activation':'HOLD: trusted target, backup/restore, secret and release approval required'}

if __name__=='__main__': print(json.dumps(plan(),sort_keys=True))
