"""One socket-only first-install action, launched as OS postgres by root broker."""
import os
import pwd
import sys


def main(action,values):
    if action not in ('first-allocate','first-authority','first-migrate','first-seed') or os.geteuid()!=pwd.getpwnam('postgres').pw_uid:
        raise ValueError('QA bootstrap unavailable')
    if action=='first-allocate':
        from allocate_qa import allocate
        allocate()
        print('QA_FIRST_ALLOCATE_PASSED')
        return
    if action=='first-authority':
        from install_draft_authority import install_first
        install_first()
        print('QA_FIRST_AUTHORITY_PASSED')
        return
    password=values.get('LAJUR_QA_MIGRATOR_PASSWORD')
    if type(password) is not str or len(password)<16 or any(c in password for c in '\x00\r\n'):
        raise ValueError('QA bootstrap unavailable')
    from django.conf import settings
    if settings.configured:raise ValueError('QA bootstrap unavailable')
    settings.configure(SECRET_KEY='bootstrap-process-only-no-sessions',
        INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django_runtime'],
        AUTH_USER_MODEL='django_runtime.User',USE_TZ=True,DEFAULT_AUTO_FIELD='django.db.models.BigAutoField',
        DATABASES={'default':{'ENGINE':'django.db.backends.postgresql','NAME':'lajur_pilot_qa',
          'USER':'lajur_qa_migrator','PASSWORD':password,'HOST':'/var/run/postgresql','PORT':'5432',
          'OPTIONS':{'connect_timeout':3,'options':'-c search_path=lajur_identity,public'}}})
    import django
    django.setup()
    if action=='first-migrate':
        from install_draft_migrations import install_first
        install_first()
    else:
        pairs=[]
        for i in (0,1):
            email=values.get('LAJUR_QA_DEMO_'+str(i)+'_EMAIL')
            secret=values.get('LAJUR_QA_DEMO_'+str(i)+'_PASSWORD')
            if type(email) is not str or type(secret) is not str or len(secret)<16:
                raise ValueError('QA bootstrap unavailable')
            pairs.append((email,secret))
        from seed_demo_identity import seed_first
        seed_first(tuple(pairs))
    print('QA_'+action.upper().replace('-','_')+'_PASSED')

if __name__=='__main__':
    try:
        if len(sys.argv)!=2:raise ValueError
        main(sys.argv[1],dict(os.environ))
    except Exception:raise SystemExit('QA bootstrap unavailable') from None
