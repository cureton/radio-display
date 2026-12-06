#include "HidLink.h"

#include <algorithm>
#include <cerrno>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <fstream>
#include <iterator>
#include <stdexcept>
#include <unistd.h>

namespace {

std::string readFile(const std::string& path)
{
    std::ifstream f(path, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(f),
                       std::istreambuf_iterator<char>());
}

}  // namespace

std::string HidLink::find()
{
    const std::string base = "/sys/class/hidraw";
    DIR* dir = opendir(base.c_str());
    if (!dir) {
        return "";
    }
    std::vector<std::string> names;
    while (dirent* e = readdir(dir)) {
        if (std::strncmp(e->d_name, "hidraw", 6) == 0) {
            names.emplace_back(e->d_name);
        }
    }
    closedir(dir);
    std::sort(names.begin(), names.end());

    const std::string reportIdItem = {'\x85', static_cast<char>(REPORT_ID)};
    for (const auto& name : names) {
        const std::string dev = base + "/" + name + "/device/";
        std::string uevent = readFile(dev + "uevent");
        std::transform(uevent.begin(), uevent.end(), uevent.begin(), ::toupper);
        if (uevent.find("HID_ID=0003:00001209:00000002") == std::string::npos) {
            continue;
        }
        // The mic-only firmware has the same USB ID but no report 2.
        if (readFile(dev + "report_descriptor").find(reportIdItem) !=
            std::string::npos) {
            return "/dev/" + name;
        }
    }
    return "";
}

HidLink::HidLink(const std::string& device)
{
    path_ = (device.empty() || device == "auto") ? find() : device;
    if (path_.empty()) {
        throw std::runtime_error(
            "no stm32-radio-head-usb head link found (USB 1209:0002 with "
            "HID report 2); is the board plugged in with HEAD_LINK firmware?");
    }
    fd_ = open(path_.c_str(), O_RDWR);
    if (fd_ < 0) {
        throw std::runtime_error("cannot open " + path_ + ": " +
                                 std::strerror(errno));
    }
}

HidLink::~HidLink()
{
    if (fd_ >= 0) {
        release();
        close(fd_);
    }
}

void HidLink::release() const
{
    static const uint8_t out[1 + REPORT_LEN] = {REPORT_ID, 0};
    if (fd_ >= 0) {
        (void)!write(fd_, out, sizeof(out));
    }
}

bool HidLink::sendFrame(const std::vector<uint8_t>& frame)
{
    if (frame.size() > CHUNK_MAX) {
        errno = EMSGSIZE;
        return false;
    }
    uint8_t out[1 + REPORT_LEN] = {};
    out[0] = REPORT_ID;
    out[1] = static_cast<uint8_t>(frame.size());
    std::copy(frame.begin(), frame.end(), out + 2);
    return write(fd_, out, sizeof(out)) == static_cast<ssize_t>(sizeof(out));
}

ssize_t HidLink::read(uint8_t* buf, size_t max)
{
    // Telephony reports (ID 1) share the device: skip anything but ours.
    while (pending_ == 0) {
        ssize_t n = ::read(fd_, report_, sizeof(report_));
        if (n < 0) {
            return -1;
        }
        if (n >= 2 && report_[0] == REPORT_ID && report_[1] <= CHUNK_MAX &&
            static_cast<size_t>(n) >= 2u + report_[1]) {
            pending_ = report_[1];
            offset_ = 2;
        }
    }
    const size_t n = std::min(max, pending_);
    std::memcpy(buf, report_ + offset_, n);
    offset_ += n;
    pending_ -= n;
    return static_cast<ssize_t>(n);
}
