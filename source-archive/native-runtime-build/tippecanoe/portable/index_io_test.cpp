#include "index_io.hpp"
#include <cassert>
#include <cstdint>
#include <cstring>
#include <fcntl.h>
#include <string>
#include <thread>
#include <vector>

static void stress(const char *folder, int threads) {
    std::string name = std::string(folder) + "/index-stress-XXXXXX";
    std::vector<char> path(name.begin(),name.end());path.push_back(0);
    int fd=mkstemp(path.data());assert(fd>=0);
    FILE *writer=fopen(path.data(),"wb");assert(writer);
    // Match the sorter's two-handle, unlinked temporary-index lifecycle.
    assert(unlink(path.data())==0);
    const size_t length=2*1024*1024+128;
    std::vector<char> block(length);
    for(int t=0;t<threads;t++) {
        memset(block.data(),t+1,length);assert(fwrite(block.data(),1,length,writer)==length);
    }
    assert(fflush(writer)==0);assert(fclose(writer)==0);
    std::vector<std::thread> workers;
    for(int t=0;t<threads;t++)workers.emplace_back([&,t]() {
        std::vector<char> data(length);
        for(int pass=0;pass<4;pass++) {
            assert(portable_index_io(fd,data.data(),length,static_cast<off_t>(t)*length,false)==0);
            for(char value:data)assert(value==char(t+1+pass));
            memset(data.data(),t+2+pass,length);
            assert(portable_index_io(fd,data.data(),length,static_cast<off_t>(t)*length,true)==0);
        }
    });
    for(auto &thread:workers)thread.join();
    for(int t=0;t<threads;t++) {
        assert(portable_index_io(fd,block.data(),length,static_cast<off_t>(t)*length,false)==0);
        for(char value:block)assert(value==char(t+5));
    }
    char tail[32];errno=0;
    assert(portable_index_io(fd,tail,sizeof(tail),static_cast<off_t>(threads)*length-16,false)==-1);
    assert(errno==EIO);assert(close(fd)==0);
    printf("UNLINKED_INDEX_STRESS_PASSED threads=%d bytes=%zu\n",threads,length*threads);
}
int main(int argc,char **argv) {
    assert(argc==2);stress(argv[1],4);stress(argv[1],30);return 0;
}
