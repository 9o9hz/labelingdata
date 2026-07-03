import os
import threading
import time

import cv2

CAMERA_INDEX = 2  # 웹캠이 여러 개면 0, 1, 2 ... 중에 맞는 번호로 바꾸세요
FRAME_WIDTH = 1280
FRAME_HEIGHT = 720
SAVE_DIR = "/home/j/labelingdata/video"
WINDOW_NAME = "USB Webcam (click to start/stop recording, q to quit)"
FPS = 30.0

clicked = False


def on_mouse(event, x, y, flags, param):
    global clicked
    if event == cv2.EVENT_LBUTTONDOWN:
        clicked = True


class FrameGrabber:
    """별도 스레드에서 계속 읽어 항상 최신 프레임만 유지 (드라이버 버퍼 누적으로 인한 지연 방지)."""

    def __init__(self, cap):
        self.cap = cap
        self.frame = None
        self.running = True
        self.thread = threading.Thread(target=self._update, daemon=True)
        self.thread.start()

    def _update(self):
        while self.running:
            ok, frame = self.cap.read()
            if ok:
                self.frame = frame

    def read(self):
        return self.frame

    def stop(self):
        self.running = False
        self.thread.join()


def main():
    os.makedirs(SAVE_DIR, exist_ok=True)

    # 백엔드를 지정하지 않으면 GStreamer가 선택될 수 있는데, 그 경우 해상도/포맷
    # set()이 파이프라인을 깨뜨려 프레임을 못 읽는 문제가 있어 V4L2를 명시한다.
    cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_V4L2)
    if not cap.isOpened():
        raise RuntimeError(f"카메라를 열 수 없습니다 (index={CAMERA_INDEX})")

    # 해상도가 커지면 카메라가 YUYV로 전송할 때 fps가 급격히 떨어지므로
    # MJPG 포맷 + 적당한 해상도로 지정해서 지연을 줄인다.
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, FPS)

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")

    grabber = FrameGrabber(cap)

    cv2.namedWindow(WINDOW_NAME)
    cv2.setMouseCallback(WINDOW_NAME, on_mouse)

    recording = False
    writer = None

    global clicked
    try:
        while True:
            frame = grabber.read()
            if frame is None:
                continue

            if clicked:
                if not recording:
                    filename = os.path.join(
                        SAVE_DIR, f"record_{time.strftime('%Y%m%d_%H%M%S')}.mp4"
                    )
                    writer = cv2.VideoWriter(filename, fourcc, FPS, (width, height))
                    recording = True
                    print(f"녹화 시작: {filename}")
                else:
                    recording = False
                    writer.release()
                    writer = None
                    print("녹화 종료")
                clicked = False

            display_frame = frame
            if recording:
                cv2.circle(display_frame, (20, 20), 8, (0, 0, 255), -1)
                writer.write(frame)

            cv2.imshow(WINDOW_NAME, display_frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        if writer is not None:
            writer.release()
        grabber.stop()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
