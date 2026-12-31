import time
print(time.gmtime(0), time.gmtime(1e9).tm_zone, time.gmtime(5).tm_gmtoff, time.localtime(1e9).tm_zone, time.localtime(1e9).tm_gmtoff)
