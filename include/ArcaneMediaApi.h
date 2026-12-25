#ifndef ARCANE_MEDIA_API_H
#define ARCANE_MEDIA_API_H

#include "ArcanePlugin.h"

#define ARCANE_MEDIA_V1 "arcane.media/1"

#ifdef __cplusplus
extern "C" {
#endif

enum {
    ARCANE_MEDIA_VIDEO = 0,
    ARCANE_MEDIA_AUDIO = 1,
    ARCANE_MEDIA_END = 3
};

/* Synchronous worker API. Supply either an authorized UTF-8 local path or a
   finite byte source. Each readAt returns the number of bytes read or -1 on
   failure. A decoder retains the callbacks and context until close(), but
   consumes path during open(). A nonzero cancelled result includes service
   revocation. All callbacks must contain exceptions, including allocation
   errors. Access to an individual decoder must be serialized by the caller. */
typedef struct ArcaneMediaInput {
    const char* path;
    void* context;
    uint64_t length;
    int64_t (ARCANE_PLUGIN_CALL *readAt)(void*, uint64_t offset, uint8_t* buffer, size_t capacity);
    int32_t (ARCANE_PLUGIN_CALL *cancelled)(void*);
} ArcaneMediaInput;

typedef struct ArcaneMediaInfo {
    int64_t durationUs;
    int32_t width, height;
    double fps;
    int32_t sampleRate, channels;
    const char* container;
    const char* videoCodec;
    const char* audioCodec;
} ArcaneMediaInfo;

typedef struct ArcaneMediaFrame {
    int64_t timeUs, durationUs;
    int32_t width, height;
    size_t bytes;
} ArcaneMediaFrame;

/* Borrowed only during each call. Strings and descriptors expire on return
   from the callback. info returns ARCANE_PLUGIN_OK on success. allocateFrame
   returns a caller-owned writable buffer until read() returns, or NULL on
   failure. Discard partial output on error. Video is tightly packed BGRA8,
   audio is 48 kHz stereo interleaved S16LE with zero width and height. */
typedef struct ArcaneMediaReply {
    void* context;
    void (ARCANE_PLUGIN_CALL *error)(void*, const char* message);
    int32_t (ARCANE_PLUGIN_CALL *info)(void*, const ArcaneMediaInfo*);
    uint8_t* (ARCANE_PLUGIN_CALL *allocateFrame)(void*, const ArcaneMediaFrame*);
} ArcaneMediaReply;

/* Hold the acquired service lease until after close() of each successful
   open, also during cancellation. An open failure transfers no handle.
   Operations return ARCANE_PLUGIN_OK or ARCANE_PLUGIN_FAILED. read also
   returns ARCANE_MEDIA_END at EOF. Time is in microseconds from the common
   presentation origin. maxEdge = 0 preserves the source display dimensions.
   Export calls require local input and a distinct, caller-reserved UTF-8
   staging path. The caller owns publication or cleanup, even on failure. */
typedef struct ArcaneMediaApi {
    uint32_t size;
    int32_t (ARCANE_PLUGIN_CALL *inspect)(const ArcaneMediaInput*, const ArcaneMediaReply*);
    int32_t (ARCANE_PLUGIN_CALL *open)(const ArcaneMediaInput*, int32_t track, int32_t maxEdge,
        const ArcaneMediaReply*, void** decoder);
    int32_t (ARCANE_PLUGIN_CALL *seek)(void* decoder, int64_t timeUs, const ArcaneMediaReply*);
    int32_t (ARCANE_PLUGIN_CALL *read)(void* decoder, const ArcaneMediaReply*);
    void (ARCANE_PLUGIN_CALL *close)(void* decoder);
    int32_t (ARCANE_PLUGIN_CALL *extract)(const ArcaneMediaInput*, const char* output,
        int64_t timeUs, int32_t maxEdge, const ArcaneMediaReply*);
    int32_t (ARCANE_PLUGIN_CALL *compress)(const ArcaneMediaInput*, const char* output,
        int32_t maxEdge, int32_t videoKbps, int32_t audioKbps, const ArcaneMediaReply*);
} ArcaneMediaApi;

/* Optional suffix on arcane.media/1. Check the descriptor size and base.size
   before accessing either operation. Both use the decoder leased via base.open,
   the same error/cancellation contract and caller-owned allocateFrame storage.
   readPng reads the next video frame after any seek. A NULL crop means the full
   frame. Coordinates are pixels after rotation and maxEdge scaling, origin
   top left. The final width and height both zero preserve the crop size.
   Two positive values fit it to exactly those dimensions after cropping.
   readWav seeks an audio decoder, returning a PCM16 WAVE clip within RIFF limits at
   16000/24000/48000 Hz, one or two channels. Seek before the next read after
   a clip. Both return ARCANE_MEDIA_END when no sample is available. Output
   frame bytes are the encoded file, with actual presentation time and duration. */
typedef struct ArcaneMediaCrop {
    int32_t x, y, width, height;
} ArcaneMediaCrop;

typedef struct ArcaneMediaObservationApi {
    ArcaneMediaApi base;
    int32_t (ARCANE_PLUGIN_CALL *readPng)(void* decoder, const ArcaneMediaCrop* crop,
        int32_t width, int32_t height, const ArcaneMediaReply*);
    int32_t (ARCANE_PLUGIN_CALL *readWav)(void* decoder, int64_t startUs, int64_t durationUs,
        int32_t sampleRate, int32_t channels, const ArcaneMediaReply*);
} ArcaneMediaObservationApi;

#ifdef __cplusplus
}
#endif
#endif
