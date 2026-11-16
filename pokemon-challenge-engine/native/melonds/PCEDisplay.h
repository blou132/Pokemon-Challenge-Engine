// SPDX-License-Identifier: GPL-3.0-or-later
// Native pixels and leased input; no process-memory access or ROM mutation.
#pragma once
#include "PCECommands.h"
#include <cstdint>
#include <cstring>

namespace PCEDisplay {
inline bool Embedded() {
#ifdef _WIN32
    static const bool enabled = qEnvironmentVariable("PCE_EMBEDDED") == "1"
        && QRegularExpression("^[a-f0-9]{32}$").match(qEnvironmentVariable("PCE_BRIDGE_SESSION")).hasMatch()
        && PCECommands::PlainPath(qEnvironmentVariable("PCE_BRIDGE_DIR"))
        && QFileInfo(qEnvironmentVariable("PCE_BRIDGE_DIR")).isDir();
    return enabled;
#else
    return false;
#endif
}
struct Header {
    char magic[8];
    uint32_t version, size, pid, width, height, stride;
    uint64_t sequence, tick;
    char session[32], hash[64];
    uint32_t active, payload;
};
static_assert(sizeof(Header) == 152, "The IPC layout must be stable across compilers");
constexpr uint32_t HeaderSize = 256, ScreenBytes = 256 * 192 * 4, VideoBytes = HeaderSize + 2 * ScreenBytes;
struct Input { uint32_t mask = 0, x = 0, y = 0; bool active = false, touch = false; };

class Host {
#ifdef _WIN32
    HANDLE videoHandle = nullptr, inputHandle = nullptr, videoMutex = nullptr, inputMutex = nullptr;
    uint8_t* video = nullptr;
    Header* input = nullptr;
    QByteArray session, hash;
    uint64_t sequence = 0, inputSequence = 0, lastFrame = 0;
    bool attempted = false;
    bool initialize(const QString& digest) {
        if (video) return hash == digest.toLatin1();
        if (attempted || !Embedded() || !QRegularExpression("^[a-f0-9]{64}$").match(digest).hasMatch()) return false;
        attempted = true;
        session = qEnvironmentVariable("PCE_BRIDGE_SESSION").toLatin1(); hash = digest.toLatin1();
        const QString base = "Local\\PCE-" + QString::fromLatin1(session) + "-";
        auto mapping = [&](const QString& name, DWORD size) {
            HANDLE handle = CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, size,
                                               reinterpret_cast<LPCWSTR>(name.utf16()));
            if (handle && GetLastError() == ERROR_ALREADY_EXISTS) { CloseHandle(handle); return HANDLE(nullptr); }
            return handle;
        };
        auto mutex = [&](const QString& name) {
            HANDLE handle = CreateMutexW(nullptr, FALSE, reinterpret_cast<LPCWSTR>(name.utf16()));
            if (handle && GetLastError() == ERROR_ALREADY_EXISTS) { CloseHandle(handle); return HANDLE(nullptr); }
            return handle;
        };
        videoHandle = mapping(base + "video", VideoBytes); inputHandle = mapping(base + "input", HeaderSize);
        videoMutex = mutex(base + "video-lock"); inputMutex = mutex(base + "input-lock");
        if (!videoHandle || !inputHandle || !videoMutex || !inputMutex) { cleanup(); return false; }
        video = static_cast<uint8_t*>(MapViewOfFile(videoHandle, FILE_MAP_WRITE, 0, 0, VideoBytes));
        input = static_cast<Header*>(MapViewOfFile(inputHandle, FILE_MAP_WRITE, 0, 0, HeaderSize));
        if (!video || !input) { cleanup(); return false; }
        std::memset(video, 0, VideoBytes); std::memset(input, 0, HeaderSize);
        Header header{};
        std::memcpy(header.magic, "PCEVID01", 8);
        header.version = 1; header.size = HeaderSize; header.pid = GetCurrentProcessId();
        header.width = 256; header.height = 192; header.stride = 1024; header.payload = 2 * ScreenBytes;
        std::memcpy(header.session, session.constData(), 32); std::memcpy(header.hash, hash.constData(), 64);
        std::memcpy(video, &header, sizeof(header));
        return true;
    }
    void cleanup() {
        if (video) UnmapViewOfFile(video); if (input) UnmapViewOfFile(input);
        video = nullptr; input = nullptr;
        for (auto handle : {videoHandle, inputHandle, videoMutex, inputMutex}) if (handle) CloseHandle(handle);
        videoHandle = inputHandle = videoMutex = inputMutex = nullptr;
    }
#endif
public:
    Host() = default;
    Host(const Host&) = delete;
    Host& operator=(const Host&) = delete;
    ~Host() {
#ifdef _WIN32
        cleanup();
#endif
    }
    bool publish(const QString& digest, const void* top, const void* bottom) {
#ifdef _WIN32
        if (!top || !bottom || !initialize(digest)) return false;
        const auto now = GetTickCount64();
        // Never throttle emulation or serialize every fast-forward frame.
        if (sequence && now - lastFrame < 16) return true;
        const auto acquired = WaitForSingleObject(videoMutex, 0);
        if (acquired != WAIT_OBJECT_0 && acquired != WAIT_ABANDONED) return false;
        auto* header = reinterpret_cast<Header*>(video);
        std::memcpy(video + HeaderSize, top, ScreenBytes);
        std::memcpy(video + HeaderSize + ScreenBytes, bottom, ScreenBytes);
        header->sequence = ++sequence; header->tick = now; header->active = 1;
        lastFrame = now;
        ReleaseMutex(videoMutex);
        return true;
#else
        return false;
#endif
    }
    Input readInput() {
        Input result;
#ifdef _WIN32
        if (!input) return result;
        const auto acquired = WaitForSingleObject(inputMutex, 0);
        if (acquired != WAIT_OBJECT_0 && acquired != WAIT_ABANDONED) return result;
        const Header state = *input;
        ReleaseMutex(inputMutex);
        const auto now = GetTickCount64();
        if (std::memcmp(state.magic, "PCEINP01", 8) || state.version != 1 || state.size != HeaderSize
            || state.pid != GetCurrentProcessId() || std::memcmp(state.session, session.constData(), 32)
            || std::memcmp(state.hash, hash.constData(), 64) || state.sequence < inputSequence
            || !state.sequence || state.tick > now || now - state.tick > 300 || state.active != 1
            || state.width > 4095 || (state.width & 48) == 48 || (state.width & 192) == 192
            || state.height > 255 || state.stride > 191 || state.payload > 1) return result;
        inputSequence = state.sequence;
        result.mask = state.width; result.x = state.height; result.y = state.stride;
        result.active = true; result.touch = state.payload == 1;
#endif
        return result;
    }
};
}
