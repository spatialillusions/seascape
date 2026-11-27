#ifndef SEASCAPE_PORTABLE_INDEX_IO_HPP
#define SEASCAPE_PORTABLE_INDEX_IO_HPP
#include <algorithm>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <pthread.h>
#include <unistd.h>

// Cygwin index sorting shares one descriptor across sort threads. Use its
// existing synchronous handle, not overlapped pread/pwrite operations. Only
// the I/O is serialized; each thread still sorts its private chunk in parallel.
static pthread_mutex_t portable_index_io_mutex = PTHREAD_MUTEX_INITIALIZER;

static int portable_index_io(int fd, char *buffer, size_t length, off_t offset, bool writing) {
    int lock_error = pthread_mutex_lock(&portable_index_io_mutex);
    if (lock_error) { errno = lock_error; return -1; }
    struct unlock_guard {
        ~unlock_guard() { pthread_mutex_unlock(&portable_index_io_mutex); }
    } unlock;
    size_t done = 0;
    auto retry_start = std::chrono::steady_clock::time_point();
    int failure = 0;
    while (done < length) {
        const size_t chunk = std::min(length - done, size_t(1024 * 1024));
        ssize_t count = -1;
        if (lseek(fd, offset + static_cast<off_t>(done), SEEK_SET) >= 0) {
            count = writing ? write(fd, buffer + done, chunk) : read(fd, buffer + done, chunk);
        }
        if (count > 0) {
            done += static_cast<size_t>(count);
            retry_start = std::chrono::steady_clock::time_point();
            continue;
        }
        failure = count == 0 ? EIO : errno;
        if (failure == EINTR) { continue; }
        if (failure == EACCES || failure == EAGAIN || failure == EBUSY || failure == EPERM) {
            auto now = std::chrono::steady_clock::now();
            if (retry_start == std::chrono::steady_clock::time_point()) { retry_start = now; }
            if (now - retry_start < std::chrono::seconds(30)) { usleep(50000); continue; }
        }
        break;
    }
    if (done != length) {
        fprintf(stderr, "portable-index-io: %s fd=%d offset=%lld requested=%zu completed=%zu errno=%d\n",
                writing ? "write" : "read", fd, static_cast<long long>(offset), length, done, failure);
        errno = failure;
        return -1;
    }
    return 0;
}
#endif
