import datetime, zoneinfo
from datetime import timedelta, timezone
from zoneinfo import ZoneInfo
rome = ZoneInfo("Europe/Rome"); ny = ZoneInfo("America/New_York")
a = datetime.datetime(2024, 7, 1, 12, tzinfo=rome); print(a.isoformat(), a.astimezone(ny), a.tzname(), a.dst(), a.utcoffset())
print(datetime.datetime(2024, 3, 31, 2, 30, tzinfo=rome).utcoffset(), datetime.datetime(2024, 10, 27, 2, 30, tzinfo=rome).utcoffset(), datetime.datetime(2024, 10, 27, 2, 30, tzinfo=rome, fold=1).utcoffset())
print(datetime.datetime(2050, 7, 1, tzinfo=ny).isoformat(), datetime.datetime(1900, 1, 1, tzinfo=ny).utcoffset(), datetime.datetime(2024, 1, 1, tzinfo=timezone.utc).astimezone(ZoneInfo("Asia/Kolkata")))
print(repr(rome), str(rome), rome.key, ZoneInfo("Europe/Rome") is rome, len(zoneinfo.available_timezones()) > 400, "Asia/Tokyo" in zoneinfo.available_timezones())
for k in ("Nope/Zone", "Europe/Nowhere"):
    try: ZoneInfo(k)
    except Exception as e: print(type(e).__name__, e)
u = a.astimezone(timezone.utc); print((u + timedelta(days=180)).astimezone(rome))
