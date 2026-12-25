## Dataset

The pothole detection dataset is not included in this repository because of its size.

**Download the dataset:** [Pothole Dataset – [https://universe.roboflow.com/bak-6b12k/pothole-idtb2](https://universe.roboflow.com/bak-6b12k/pothole-idtb2)]

### Setup

1. Download the dataset from the source linked above.
2. Extract it into the `datasets/` directory.
3. Ensure the dataset contains the required images and YOLO segmentation labels.
4. Update the paths in `data.yaml` according to your local directory structure.

### Dataset Structure

```text
datasets/
├── train/
│   ├── images/
│   └── labels/
├── valid/
│   ├── images/
│   └── labels/
└── data.yaml
```

**Note:** The trained model weights are available separately in the `weights/` directory.
