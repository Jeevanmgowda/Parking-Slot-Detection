"""Thin wrapper around Ultralytics YOLOv8 that returns only vehicle boxes."""
VEHICLE_CLASSES = [2, 3, 5, 7]  # COCO: car, motorcycle, bus, truck


class CarDetector:
    def __init__(self, weights="yolov8n.pt", imgsz=960, conf=0.25, classes=VEHICLE_CLASSES, device=None):
        from ultralytics import YOLO  # imported here so tests don't need torch

        self.model = YOLO(weights)
        self.imgsz = imgsz
        self.conf = conf
        # pretrained COCO model -> vehicle classes. A model fine-tuned on PKLot has its own
        # class ids: pass classes=None (CLI: --all-classes) to keep every class.
        self.classes = classes
        self.device = device

    def detect(self, frame):
        """Return [(x1, y1, x2, y2, conf), ...]."""
        res = self.model.predict(frame, imgsz=self.imgsz, conf=self.conf, classes=self.classes,
                                 device=self.device, verbose=False)[0]
        boxes = []
        if res.boxes is not None and len(res.boxes):
            xyxy = res.boxes.xyxy.cpu().numpy()
            confs = res.boxes.conf.cpu().numpy()
            for (x1, y1, x2, y2), c in zip(xyxy, confs):
                boxes.append((float(x1), float(y1), float(x2), float(y2), float(c)))
        return boxes
