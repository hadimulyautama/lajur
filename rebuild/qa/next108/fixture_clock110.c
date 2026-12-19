/* QA only. Applied exclusively to the owned disposable PG container.
 * Realtime advances by an explicit offset; monotonic clocks/sleeps are untouched.
 * Missing/invalid offset is fatal, never a silent fallback to a different date.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>
static void fail(void){const char msg[]="asset105 fixture clock invalid\n";ssize_t written=write(2,msg,sizeof(msg)-1);(void)written;_exit(78);}
static long offset(void){
 const char *flag=getenv("ASSET105_FIXTURE_CLOCK"),*path=getenv("ASSET105_CLOCK_FILE");
 if(!flag||strcmp(flag,"OWNED_SYNTHETIC_PG_ONLY")||!path||path[0]!='/')fail();
 int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);if(fd<0)fail();
 char buf[64];ssize_t n=read(fd,buf,sizeof(buf)-1);close(fd);if(n<=0||n>32)fail();buf[n]=0;
 /* Manual bounded decimal parser also avoids newer-host glibc strtol ABI. */
 long x=0;ssize_t i=0;for(;i<n&&buf[i]>='0'&&buf[i]<='9';i++){
  x=x*10+(buf[i]-'0');if(x>90L*86400)fail();
 }
 if(i==0||!(i==n||(i==n-1&&buf[i]=='\n'))){fail();}
 return x;
}
int clock_gettime(clockid_t id,struct timespec *out){
 static int(*real_fn)(clockid_t,struct timespec*);if(!real_fn){real_fn=dlsym(RTLD_NEXT,"clock_gettime");if(!real_fn)fail();}
 int r=real_fn(id,out);if(!r&&(id==CLOCK_REALTIME||id==CLOCK_REALTIME_COARSE))out->tv_sec+=offset();return r;
}
int gettimeofday(struct timeval *out,void *tz){
 static int(*real_fn)(struct timeval*,void*);if(!real_fn){real_fn=dlsym(RTLD_NEXT,"gettimeofday");if(!real_fn)fail();}
 int r=real_fn(out,tz);if(!r)out->tv_sec+=offset();return r;
}
time_t time(time_t *out){
 static time_t(*real_fn)(time_t*);if(!real_fn){real_fn=dlsym(RTLD_NEXT,"time");if(!real_fn)fail();}
 time_t value=real_fn(NULL);if(value!=(time_t)-1)value+=offset();if(out)*out=value;return value;
}
