#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Native GTK window for the local NexOS control center (no remote browsing)."""
import sys
from urllib.parse import urlsplit
try:
    import gi
    gi.require_version('Gtk','3.0')
    gi.require_version('WebKit2','4.1')
    from gi.repository import Gtk, WebKit2
except (ImportError,ValueError):
    sys.exit('Install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1, or use the browser launcher.')
url=sys.stdin.readline().strip()
origin=urlsplit(url)
if origin.scheme!='http' or origin.hostname!='127.0.0.1' or not origin.port: sys.exit('Invalid local session URL.')
window=Gtk.Window(title='NexOS Control Center'); window.set_default_size(1360,850)
window.connect('destroy',Gtk.main_quit)
context=WebKit2.WebContext.new_ephemeral()
view=WebKit2.WebView.new_with_context(context)
settings=view.get_settings(); settings.set_enable_developer_extras(False); settings.set_enable_write_console_messages_to_stdout(False)

def decide(view,decision,kind):
    if kind in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION,WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
        uri=urlsplit(decision.get_navigation_action().get_request().get_uri())
        if kind==WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION or (uri.scheme,uri.netloc)!=(origin.scheme,origin.netloc):
            decision.ignore(); return True
    return False
view.connect('decide-policy',decide)
view.connect('permission-request',lambda _view,request: (request.deny(),True)[1])
window.add(view); window.show_all(); view.load_uri(url); Gtk.main()
