import pyaudiowpatch as pyaudio
import time 
import numpy as np
from matplotlib.animation import FuncAnimation
import matplotlib.pyplot as plt


def listen_for_water():
    BLOCK_SIZE = 2048      # ~42ms chunks for fast reaction
    THRESHOLD = 0.035       # Adjust between 0.01 (quiet) and 1.0 (max)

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
            plt.ion()  # Turn on interactive live mode
            times, values = [], []
            start_time = time.time()
            while True:
                raw_data = stream.read(BLOCK_SIZE, exception_on_overflow=False)
                data = np.frombuffer(raw_data, dtype=np.float32)

                if data.size == 0:
                    time.sleep(0.01)
                    continue

                # Calculate RMS (average loudness) of the audio chunk
                volume = np.sqrt(np.mean(data**2))

                # Uncomment the line below to see live volume levels while calibrating:
                print(f"Current volume: {volume:.4f}", flush=True)

                if volume > THRESHOLD:
                    print(f"ALERT! Loud sound detected (Volume: {volume:.3f})", flush=True)
                    #return

                times.append(round(time.time() - start_time, 3))  # Elapsed seconds to 1ms
                values.append(float(volume))  # Replace with your data

                plt.clf()  # Clear previous frame
                plt.plot(times[-45:], values[-45:], marker="o")  # Plot last 15 points
                plt.pause(0.25)  # Pause 1 second and refresh window

        finally:
            stream.stop_stream()
            stream.close()

listen_for_water()