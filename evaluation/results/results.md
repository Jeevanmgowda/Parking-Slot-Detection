| Method | Accuracy | Precision | Recall | F1 | FPS |
|---|---|---|---|---|---|
| classical (edge) | 75.5% | 77.1% | 85.8% | 81.2% | 27.8 |
| classical (adaptive) | 81.9% | 88.1% | 81.9% | 84.8% | 30.2 |
| yolo | 98.4% | 99.8% | 97.6% | 98.7% | 23.1 |

Accuracy by lighting:

| Lighting | Classical (edge) | Classical (adaptive) | YOLO | Slots |
|---|---|---|---|---|
| cloudy | 76.7% | 82.2% | 98.3% | 1320 |
| rainy | 79.1% | 80.4% | 98.9% | 1306 |
| sunny | 70.9% | 83.2% | 98.0% | 1360 |

Confusion matrix (classical (edge); rows=true, cols=pred):

| | pred free | pred occupied |
|---|---|---|
| true free | 895 | 628 |
| true occupied | 349 | 2114 |

Confusion matrix (classical (adaptive); rows=true, cols=pred):

| | pred free | pred occupied |
|---|---|---|
| true free | 1250 | 273 |
| true occupied | 447 | 2016 |

Confusion matrix (yolo; rows=true, cols=pred):

| | pred free | pred occupied |
|---|---|---|
| true free | 1518 | 5 |
| true occupied | 59 | 2404 |

Misclassified slot-frames: classical (edge) 977, classical (adaptive) 720, yolo 64 (crops of the first 6 per method in errors/)

Conditions: 150 labelled frames (50 used to fit the classical thresholds: edge 0.104, adaptive 0.129; 100 test frames), weights=yolov8s.pt, imgsz=1280, timing on NVIDIA GeForce RTX 3050 6GB Laptop GPU (warm-up excluded).