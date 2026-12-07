import cv2 
import numpy as np
from mss import MSS
import pydirectinput as pdi

pdi.PAUSE = 0

print("starting computer vision")
MONITOR = {"top": 100, "left": 1280, "width": 1280, "height": 1340} #screen coordinates
low_white_bgr = 225
lower_white = np.array([low_white_bgr, low_white_bgr, low_white_bgr])
upper_white = np.array([255, 255, 255])

lower_green = np.array([0, 120, 0])
upper_green = np.array([125, 255, 125])
with MSS() as sct:
    while True:
        #Grab the raw screenshot from that region
        raw_img = sct.grab(MONITOR)

        #Convert it into a NumPy array that OpenCV understands instead of mss wrapper obj
        frame = np.array(raw_img)

        #Drop the Alpha (transparency) channel: BGRA -> BGR to be compatible with cv2
        bgr_image = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

        #convert to black and white image
        mask = cv2.inRange(bgr_image, lower_white, upper_white)
        #mask = cv2.inRange(bgr_image, lower_green, upper_green)



        #traces outer outlines of shapes and ignore inner holes
        #cv2.CHAIN_APPROX_SIMPLE: Compresses the outline data so it runs fast
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # filled = np.zeros_like(mask)
        #cv2.drawContours(filled, [contours], -1, 255, thickness=-1)

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 10:
                continue
            area = cv2.contourArea(cnt)
            perimeter = cv2.arcLength(cnt, True)
            circularity = 4 * np.pi * (area / (perimeter * perimeter))
            if circularity > 0.8:
                # 'area' here is ALREADY the total filled area of the circle!
                print(f"Closed circle! Filled area: {area}")

        if contours:
            largest = max(contours, key=cv2.contourArea)

            #only move if the blob is big enough to be the fish
            #if cv2.contourArea(largest) > 100:
            M = cv2.moments(largest) #finds the 'mass' of the pixels
            


            #find center of fish
            #M["00"] total num of pixels
            #M["10"] sum of all x coords
            #M["01"] sum of all y coords
            if M["m00"] != 0:
                cx = int(M["m10"] / M["m00"])
                cy = int(M["m01"] / M["m00"])

                #draw a green dot on B&W mask preview
                cv2.circle(bgr_image, (cx, cy), 20, (0, 255, 0), -1)

                #cv2.imshow("Captured Region", bgr_image)
                cv2.imshow("Mask", mask)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

                #add center of fish coords to monitor coords
                screen_x = cx + MONITOR["left"]
                screen_y = cy + MONITOR["top"]

                #move mouse to coords
                #pdi.moveTo(screen_x,screen_y)
                

    cv2.destroyAllWindows()
    cv2.waitKey(1)