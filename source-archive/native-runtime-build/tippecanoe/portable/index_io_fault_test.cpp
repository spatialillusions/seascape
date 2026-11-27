#include <algorithm>
#include <atomic>
#include <cassert>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <pthread.h>
#include <unistd.h>
static std::atomic<int> read_faults(3),write_faults(1);
static bool permanent_denial=false;
static ssize_t test_read(int fd,void *buffer,size_t size) {
    if(permanent_denial || read_faults.fetch_sub(1)>0) { errno=EACCES;return -1; }
    return ::read(fd,buffer,std::min(size,size_t(13)));
}
static ssize_t test_write(int fd,const void *buffer,size_t size) {
    if(write_faults.fetch_sub(1)>0) { errno=EINTR;return -1; }
    return ::write(fd,buffer,std::min(size,size_t(7)));
}
// Compile-time syscall substitution tests the production helper unchanged.
#define read test_read
#define write test_write
#include "index_io.hpp"
#undef read
#undef write
int main(int argc,char **argv) {
    assert(argc==2);char path[4096];snprintf(path,sizeof(path),"%s/index-fault-XXXXXX",argv[1]);
    int fd=mkstemp(path);assert(fd>=0);assert(unlink(path)==0);
    char expected[128],got[128];memset(expected,42,sizeof(expected));
    assert(portable_index_io(fd,expected,sizeof(expected),0,true)==0);
    assert(portable_index_io(fd,got,sizeof(got),0,false)==0);
    assert(memcmp(expected,got,sizeof(got))==0);
    puts("TRANSIENT_EACCES_EINTR_AND_PARTIAL_IO_PASSED");
    permanent_denial=true;auto start=std::chrono::steady_clock::now();
    assert(portable_index_io(fd,got,sizeof(got),0,false)==-1);assert(errno==EACCES);
    auto seconds=std::chrono::duration_cast<std::chrono::seconds>(std::chrono::steady_clock::now()-start).count();
    assert(seconds>=29 && seconds<35);assert(close(fd)==0);
    printf("PERMANENT_PERMISSION_ERROR_BOUNDED_PASSED seconds=%lld\n",static_cast<long long>(seconds));return 0;
}
