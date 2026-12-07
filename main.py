from sys import exit
from mss import MSS
import time
import threading
import cv2
import numpy as np
import pygetwindow as gw
import pyaudiowpatch as pyaudio
import pydirectinput as pdi

pdi.PAUSE = 0

WATER_THRESHOLD = 0.026 # sound threshold to mark start of fishing; 0.01 (quiet) to 1.0 (max)
CATCH_THRESHOLD = 0.017 # sound threshold to mark end of fishing; 0.01 (quiet) to 1.0 (max)
DURATION = 3.1           # computer vision duration, as close as possible to time spent fishing
LOW_WHITE_BGR = 225    # 0-255 lower threshold for acceptable white
COOLDOWN = 2.0         # Seconds to wait before alerting again
MONITOR = {"top": 100, "left": 1280, "width": 1280, "height": 1240} #screen coordinates
MONITOR_CENTER = {
    "x": int(MONITOR["left"] + (MONITOR["width"] / 2)), 
    "y": int(MONITOR["top"] + (MONITOR["height"] / 2)), 
}

def focus_window():
    title_substring = "FarFarWest  "
    print(f"Focusing '{title_substring}'")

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

    time.sleep(0.1)
    if not win.isActive:
            raise RuntimeError("Failed to focus far far west window")
    #time.sleep(2)
    return True


def listen_for_water(volume_threshold):
    BLOCK_SIZE = 2048       # ~42ms chunks for fast reaction

    with pyaudio.PyAudio() as p:
        # Automatically grab the default Windows WASAPI loopback device
        speakers = p.get_default_wasapi_loopback()

        stream = p.open(
            format=pyaudio.paFloat32,
            channels=speakers["maxInputChannels"],
            rate=int(speakers["defaultSampleRate"]),
            frames_per_buffer=BLOCK_SIZE,
            input=True,
            input_device_index=speakers["index"],
        )

        print("Listening for loud sounds...", flush=True)
        try:
            while True:
                raw_data = stream.read(BLOCK_SIZE, exception_on_overflow=False)
                data = np.frombuffer(raw_data, dtype=np.float32)

                if data.size == 0:
                    time.sleep(0.01)
                    continue

                # Calculate RMS (average loudness) of the audio chunk
                volume = np.sqrt(np.mean(data**2))

                # Uncomment the line below to see live volume levels while calibrating:
                #print(f"Current volume: {volume:.4f}", flush=True)

                if volume > volume_threshold:
                    print(f"ALERT! Loud sound detected (Volume: {volume:.3f})", flush=True)
                    return()
        finally:
            stream.stop_stream()
            stream.close()


def screen_vision():

    #follow fish using white mask
    def fish_tracker():
        global LOW_WHITE_BGR
        lower_white = np.array([LOW_WHITE_BGR, LOW_WHITE_BGR, LOW_WHITE_BGR])
        upper_white = np.array([255, 255, 255])

        while not done_fishing_event.is_set():
            with new_frame_cond:
                new_frame_cond.wait()
                image = bgr_image[0]

            #convert to black and white image
            white_mask = cv2.inRange(image, lower_white, upper_white)
            #traces outer outlines of shapes and ignore inner holes
            #cv2.CHAIN_APPROX_SIMPLE: Compresses the outline data so it runs fast
            white_contours, _ = cv2.findContours(white_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if white_contours:
                largest = max(white_contours, key=cv2.contourArea)

                #only move if the blob is big enough to be the fish
                if cv2.contourArea(largest) > 50:
                    M = cv2.moments(largest) #finds the 'mass' of the pixels

                    #find center of fish
                    if M["m00"] != 0:                       #M["00"] total num of pixels
                        cx = int(M["m10"] / M["m00"])       #M["10"] sum of all x coords
                        cy = int(M["m01"] / M["m00"])       #M["01"] sum of all y coords

                        #add center of fish coords to monitor coords
                        screen_x = cx + MONITOR["left"]
                        screen_y = cy + MONITOR["top"]

                        #move mouse to coords
                        pdi.moveTo(screen_x,screen_y)

                        #DEBUG HELP
                        #draw a green dot where the program is looking
                        #cv2.circle(bgr_image[0], (cx, cy), 200, (0, 255, 0), -1)

                        # cv2.imshow("Mask white", white_mask)
                        # if cv2.waitKey(1) & 0xFF == ord("q"):
                        #     cv2.destroyAllWindows()
                        #     cv2.waitKey(1)
        

    # check green mask for complete circle
    def is_fishing_done():
        lower_green = np.array([0, 120, 0])
        upper_green = np.array([125, 255, 125])

        time.sleep(2)
        print("checking for green circle...")
        while not done_fishing_event.is_set():
            with new_frame_cond:
                new_frame_cond.wait()
                image = bgr_image[0]

            green_mask = cv2.inRange(image, lower_green, upper_green)
            green_contours, _ = cv2.findContours(green_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            sorted_contours = sorted(green_contours, key=cv2.contourArea, reverse=True)
            debug_img = image.copy()                #get size
            debug_img = np.zeros_like(green_mask)   #make all black

            count=0
            for cnt in sorted_contours[:3]:
                count+=1
                cv2.drawContours(debug_img, [cnt], -1, (255, 255, 255), -1) 
                png_name = f"debug_contour_{count}.png"
                cv2.imwrite(png_name, debug_img)
            
            
            area = cv2.contourArea(sorted_contours[0])
            #print("area: ", area)
            if 1100 > area > 300 :
                print("big area detected, stopping computer vision | AREA: ", area)
                done_fishing_event.set()

                # count += 1
                # print(
                #     "total green contours: ", len(green_contours), 
                #     " | count: ", count,
                #     " | area: ", area
                # )
                return()
                
                # debug_img = image.copy()
                # debug_img = np.zeros_like(green_mask)
                # cv2.drawContours(debug_img, [cnt], -1, (255, 255, 255), -1)
                # cv2.imwrite("debug_contour.png", debug_img)
    
            #DEBUG HELP
            # debug_img = image.copy()
            # cv2.drawContours(debug_img, green_contours, -1, (0, 0, 255), 2)
            # cv2.imshow("Contours", debug_img)
            # cv2.waitKey(1)

            # cv2.imshow("Mask green", green_mask)
            # if cv2.waitKey(1) & 0xFF == ord("q"):
            #     cv2.destroyAllWindows()
            #     cv2.waitKey(1)
            #     return()


    print("starting computer vision")
    global DURATION
    global MONITOR
    with MSS() as sct:
        new_frame_cond = threading.Condition()
        done_fishing_event = threading.Event()

        bgr_image = None

        print("creating fish_tracker white mask thread")
        t_fish_tracker = threading.Thread(target=fish_tracker, daemon=True)
        t_fish_tracker.start()

        # print("creating is_fishing_done green circle thread")
        # t_is_fishing_done = threading.Thread(target=is_fishing_done, daemon=True)
        # t_is_fishing_done.start()
        
        start_time = time.time()
        while time.time() - start_time < DURATION:
            #Grab the raw screenshot from that region
            raw_img = sct.grab(MONITOR)
            #Convert it into a NumPy array that OpenCV understands instead of mss wrapper obj
            frame = np.array(raw_img)
            #Drop the Alpha (transparency) channel: BGRA -> BGR to be compatible with cv2
            bgr_image = [cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)]

            with new_frame_cond:
                new_frame_cond.notify_all()

            if done_fishing_event.is_set():
                return()

            #DEBUG HELP
            # cv2.imshow("Captured Region", bgr_image[0])
            # if cv2.waitKey(1) & 0xFF == ord("q"):
            #     break

    print("timer expired, stopping computer vision")
    done_fishing_event.set()


    

def left_click():
    #MONITOR_CENTER["x"], MONITOR_CENTER["y"]
    pdi.leftClick()
    print("Left Clicking")

def right_click():
    pdi.rightClick()
    print("Right Clicking")


# done_fishing = threading.Event()
focus_window()
try:
    while True:
        left_click()            #cast rod
        time.sleep(4)
        listen_for_water(WATER_THRESHOLD)
        left_click()            #reel fish
        screen_vision()
        time.sleep(2)
        right_click()           #pocket fish
        time.sleep(COOLDOWN)
except KeyboardInterrupt:
    print("Exiting")
    exit()