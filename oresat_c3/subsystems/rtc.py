"""Common RTC functions."""

import os
import struct
from datetime import datetime, timezone
from fcntl import ioctl
from time import CLOCK_REALTIME, clock_settime, time

from olaf import logger

"""
    Default string name "rtc-rv3028" is temporary.
    Add Udev rules... should reflect:
        /dev/rtc0 -> [octavo_rtc, main_rtc, etc...]
        /dev/rtc1 -> [ext_rtc, rv3028, etc...]
        Where i in rtc{i} is dynamic
"""
def get_rtc_id(dev_name: str="rtc-rv3028") -> int:
    """
    Get RTC device identifier
    Parameters
    ----------
    str: dev_name
        String to get RTC's name file/id. Defaults to rv3028.

    Returns
    -------
    int:
        The RTC device id number or -1
    """

    for i in range(2):
        rtc_dev_path = f"/sys/class/rtc/rtc{i}"
        if os.path.exists(rtc_dev_path):
            rtc_name_path = f"{rtc_dev_path}/name"

            with open(rtc_name_path, "r") as f:
                if dev_name in f.read():
                    return i
        else:
            logger.error(f"RTC does not exist: {rtc_dev_path}")
    return -1


def get_rtc_time(rtc_id: int = 0) -> float:
    """
    Get the RTC time.

    Parameters
    ----------
    int: rtc_id
        RTC device id number or -1

    Returns
    -------
    float:
        The RTC time or -1.0 on error.
    """

    if rtc_id == -1:
        rtc = "rtc0"
    else:
        rtc = f"rtc{rtc_id}"

    rtc_time_path = f"/sys/class/rtc/{rtc}/since_epoch"
    if not os.path.exists(rtc_time_path):
        logger.error("RTC does not exist")
        return -1.0

    with open(rtc_time_path, "r") as f:
        ts = float(f.read())

    return ts


def set_rtc_time(ts: float, rtc_id: int = 0) -> bool:
    """
    Set the RTC time.

    Note: All times older than January 1, 2000 are round upi to Januay 1, 2000 at midmight.

    Parameters
    -----------
    float: ts
        The timestamp to set the RTC to.

    int: rtc_id
        RTC device id number or -1.
    """

    if rtc_id == -1:
        rtc = "rtc0" 
        rtc_id = 0
    else:
        rtc = f"rtc{rtc_id}"

    rtc_path = f"/dev/rtc{rtc_id}"
    if not os.path.exists(rtc_path):
        logger.error("RTC does not exist")
        return False
    if os.geteuid() != 0:
        logger.error("failed to set RTC time due to permission error")
        return False

    if ts < 946713600:  # Januay 1, 2000 midnight
        values = (0, 0, 0, 1, 0, 100, 0, 0, 0)
    else:
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        # last 3 values (wday, yday, isdst) are unused
        values = (dt.second, dt.minute, dt.hour, dt.day, dt.month - 1, dt.year - 1900, 0, 0, 0)
    raw = struct.pack("9i", *values)
    with open(rtc_path) as f:
        ioctl(f, 0x4024700A, raw)  # magic number is the ioctl request code to set rtc time
    return True


def set_rtc_time_to_system_time() -> bool:
    """
    Set the RTC time to the system time.
    """

    if os.geteuid() != 0:
        logger.error("failed to set RTC time from system time due to permission error")
        return False

    ret = True
    for i in range(2):
        dev_path = f"/dev/rtc{i}"
        if os.path.exists(dev_path):
            ret = set_rtc_time(time(), i) and ret
    return ret

def set_system_time_to_rtc_time() -> bool:
    """
    Set the system time to the RTC time.
    """

    if os.geteuid() != 0:
        logger.error("failed to set system time from RTC time due to permission error")
        return False

    ts = get_rtc_time(get_rtc_id())
    if ts < 0:
        logger.error("RTC does not exist")
        return False

    clock_settime(CLOCK_REALTIME, ts)
    return set_rtc_time_to_system_time()
