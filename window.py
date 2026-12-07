import pygetwindow as gw
import time

def focus_window(title_substring):
    # Find all windows matching part of the title
    windows = gw.getWindowsWithTitle(title_substring)
    
    if not windows:
        print(f"Window '{title_substring}' not found!")
        return False

    win = windows[0]
    
    # Restore it if it's currently minimized
    if win.isMinimized:
        win.restore()
        
    win.activate()
    time.sleep(0.1)  # Brief pause for Windows animation
    return True

focus_window("FarFarWest  ")
