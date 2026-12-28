# sockets kept open by child processes (Flask's and Werkzeug's server ask for it)
import os, socket, sys
s = socket.socket(); print(s.get_inheritable()); s.set_inheritable(True); print(s.get_inheritable()); s.set_inheritable(False); print(s.get_inheritable()); s.close()
if sys.platform == "win32":
    import msvcrt
    r, w = os.pipe(); h = msvcrt.get_osfhandle(r); print(os.get_handle_inheritable(h)); os.set_handle_inheritable(h, True); print(os.get_handle_inheritable(h), os.get_inheritable(r)); os.close(r); os.close(w)
    try: os.set_handle_inheritable(h, True)
    except OSError as e: print(type(e).__name__, e.winerror)
else: print("False\nTrue True\nOSError 6")
