#ifndef HIDLINK_H
#define HIDLINK_H

#include <cstddef>
#include <cstdint>
#include <string>
#include <sys/types.h>
#include <vector>

/*
 * Head link of the stm32-radio-head-usb board (USB 1209:0002): the FT-9700
 * head unit over a vendor-defined HID collection, through Linux hidraw.
 *
 *   Output report 2: [2, 42, <42-byte display frame>, zero padding] (64 bytes)
 *   Input report 2:  [2, n, <n raw bytes from the head>, zero padding]
 *
 * The board refreshes the head with the last display frame by itself, so a
 * frame only needs sending when the display changes.
 */
class HidLink {
public:
    static constexpr uint8_t REPORT_ID = 2;
    static constexpr size_t REPORT_LEN = 63;        // after the report ID
    static constexpr size_t CHUNK_MAX = REPORT_LEN - 1;

    // Opens `device`, or finds the board's hidraw node when it is "auto"
    // or empty. Throws std::runtime_error on failure.
    explicit HidLink(const std::string& device);
    ~HidLink();
    HidLink(const HidLink&) = delete;
    HidLink& operator=(const HidLink&) = delete;

    const std::string& path() const { return path_; }

    // Sends one whole display frame. Returns false on a write error.
    bool sendFrame(const std::vector<uint8_t>& frame);

    // Like read(2) on a serial port: blocks until bytes from the head
    // arrive, returns how many were copied, or -1 with errno set.
    ssize_t read(uint8_t* buf, size_t max);

    // The board's hidraw node with the head link, or "" if none is found.
    static std::string find();

private:
    int fd_ = -1;
    std::string path_;
    uint8_t report_[64] = {};
    size_t pending_ = 0;    // payload bytes of report_ not yet returned
    size_t offset_ = 0;
};

#endif  // HIDLINK_H
