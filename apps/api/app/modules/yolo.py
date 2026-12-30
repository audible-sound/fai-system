import torch


def device() -> str:
    """Return the CUDA device when it is available, otherwise the CPU."""
    return "cuda:0" if torch.cuda.is_available() else "cpu"


def predict_boxes(model, image, *, imgsz: int, conf: float, device: str):
    """Run the detector on one frame and return its boxes."""
    return model.predict(
        image, imgsz=imgsz, conf=conf, device=device, verbose=False
    )[0].boxes.cpu().numpy()


def box_pixels(xyxyn, width: float, height: float) -> list[float]:
    """Turn a normalised xyxy box into pixels of the original video."""
    x1, y1, x2, y2 = xyxyn
    return [x1 * width, y1 * height, x2 * width, y2 * height]
