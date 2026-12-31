# -*- coding: utf-8 -*-
"""Real MVTec AD evaluation for P10-04.

Uses an existing DTSNet checkpoint; no training and no fabricated heatmaps.
Run from the DTSNet source directory so its model/dataset packages are importable.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from sklearn.metrics import average_precision_score, roc_auc_score


def cal_anomaly_map(fs_list, ft_list, out_size=256, amap_mode="plus", selected_layers=(0, 1, 2)):
    """DTSNet anomaly map formula, copied locally to avoid its skimage import."""
    anomaly_map = np.ones([out_size, out_size]) if amap_mode == "mul" else np.zeros([out_size, out_size])
    for i in selected_layers:
        fs, ft = fs_list[i], ft_list[i]
        a_map = 1 - F.cosine_similarity(fs, ft)
        a_map = torch.unsqueeze(a_map, dim=1)
        a_map = F.interpolate(a_map, size=out_size, mode="bilinear", align_corners=True)
        a_map = a_map[0, 0, :, :].to("cpu").detach().numpy()
        if amap_mode == "mul":
            anomaly_map *= a_map
        else:
            anomaly_map += a_map
    return anomaly_map, None


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _save_visual(img_bgr, amap, mask, outdir, stem):
    os.makedirs(outdir, exist_ok=True)
    amap_u8 = np.uint8(np.clip(amap / max(float(amap.max()), 1e-9), 0, 1) * 255)
    heat = cv2.applyColorMap(amap_u8, cv2.COLORMAP_JET)
    overlay = cv2.addWeighted(img_bgr, 0.55, heat, 0.45, 0)
    mask_2d = np.squeeze(mask)
    mask_u8 = (mask_2d > 0.5).astype(np.uint8) * 255
    cv2.imwrite(os.path.join(outdir, stem + "_heatmap.png"), heat)
    cv2.imwrite(os.path.join(outdir, stem + "_overlay.png"), overlay)
    cv2.imwrite(os.path.join(outdir, stem + "_mask.png"), mask_u8)
    return {"heatmap": os.path.join(outdir, stem + "_heatmap.png"),
            "overlay": os.path.join(outdir, stem + "_overlay.png"),
            "mask": os.path.join(outdir, stem + "_mask.png")}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", required=True)
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--dataset-path", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-images", type=int, default=0)
    ap.add_argument("--image-size", type=int, default=256)
    ap.add_argument("--encoder-weights", default=None,
                    help="local torchvision wide_resnet50_2 weights; required for offline evaluation")
    ap.add_argument("--calib-json", default=None,
                    help="optional external calibration thresholds {'image_threshold':..,'pixel_threshold':..}")
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    from model.resnet import wide_resnet50_2
    from model.de_resnet import de_wide_resnet50_2
    from model.apr import APR
    from scipy.ndimage import gaussian_filter
    from torchvision import transforms
    from PIL import Image

    class MVTecDataset_test(torch.utils.data.Dataset):
        """Exact MVTec test split reader without the training-only imgaug import."""
        def __init__(self, dataset_path, resize):
            self.img_root = os.path.join(dataset_path, "test")
            self.gt_root = os.path.join(dataset_path, "ground_truth")
            self.resize = resize
            self.img_paths, self.gt_paths, self.labels, self.types = [], [], [], []
            for defect in sorted(os.listdir(self.img_root)):
                imgs = sorted(__import__("glob").glob(os.path.join(self.img_root, defect, "*.png")))
                if defect == "good":
                    self.img_paths.extend(imgs)
                    self.gt_paths.extend([0] * len(imgs))
                    self.labels.extend([0] * len(imgs))
                    self.types.extend(["good"] * len(imgs))
                else:
                    gts = sorted(__import__("glob").glob(os.path.join(self.gt_root, defect, "*.png")))
                    self.img_paths.extend(imgs)
                    self.gt_paths.extend(gts)
                    self.labels.extend([1] * len(imgs))
                    self.types.extend([defect] * len(imgs))
            self.transform = transforms.Compose([
                transforms.ToTensor(),
                transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
            ])
            self.gt_transform = transforms.Compose([transforms.Resize(resize), transforms.ToTensor()])

        def __len__(self):
            return len(self.img_paths)

        def __getitem__(self, idx):
            p = self.img_paths[idx]
            raw = cv2.imread(p)
            if raw is None:
                raise ValueError("IMAGE_READ_ERROR: %s" % p)
            img = cv2.cvtColor(raw, cv2.COLOR_BGR2RGB)
            img = cv2.resize(img.astype(np.float32) / 255.0, self.resize)
            img = self.transform(img).float()
            gt = self.gt_paths[idx]
            if gt == 0:
                mask = torch.zeros([1, img.shape[-1], img.shape[-1]])
            else:
                mask = self.gt_transform(Image.open(gt).convert("L"))
            return img, mask, self.labels[idx], self.types[idx], p

    try:
        ckpt = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    except Exception as exc:
        raise SystemExit("UNSAFE_CHECKPOINT_REJECTED: %s (P12 does not load arbitrary pickle objects)" % exc)
    encoder, bn = wide_resnet50_2(pretrained=False)
    if args.encoder_weights:
        if not os.path.isfile(args.encoder_weights):
            raise SystemExit("ENCODER_WEIGHTS_UNAVAILABLE: %s" % args.encoder_weights)
        state = torch.load(args.encoder_weights, map_location="cpu", weights_only=True)
        encoder.load_state_dict(state)
    decoder = de_wide_resnet50_2(pretrained=False)
    rec = APR(base=64, temp=0.5, sigma=0.1)
    if "encoder" in ckpt:
        encoder.load_state_dict(ckpt["encoder"])
    elif not args.encoder_weights:
        raise SystemExit("ENCODER_WEIGHTS_UNAVAILABLE: pass --encoder-weights or use a checkpoint containing an encoder state")
    if "bn" in ckpt:
        bn.load_state_dict(ckpt["bn"])
    if "decoder" in ckpt:
        decoder.load_state_dict(ckpt["decoder"])
    if "rec" in ckpt:
        rec.load_state_dict(ckpt["rec"])
    encoder = encoder.to(device).eval()
    bn = bn.to(device).eval()
    decoder = decoder.to(device).eval()
    rec = rec.to(device).eval()

    category_dir = os.path.join(args.dataset_path, args.category)
    ds = MVTecDataset_test(dataset_path=category_dir, resize=(args.image_size, args.image_size))
    loader = torch.utils.data.DataLoader(ds, batch_size=1, shuffle=False)
    out_visuals = os.path.join(args.out, "visuals")
    rows = []
    image_labels = []
    image_scores = []
    pixel_labels = []
    pixel_scores = []
    anomalies_left = 12
    normals_left = 6
    with torch.no_grad():
        for idx, (img, gt, label, _, path) in enumerate(loader):
            if args.max_images and idx >= args.max_images:
                break
            img = img.to(device)
            inputs = encoder(img)
            outputs = decoder(bn(inputs))
            outputs = rec(outputs, inputs)
            amap, _ = cal_anomaly_map(inputs, outputs, img.shape[-1], amap_mode="a")
            amap = gaussian_filter(amap, sigma=4)
            mask = gt.squeeze(0).cpu().numpy().astype(np.float32)
            mask[mask > 0.5] = 1
            mask[mask <= 0.5] = 0
            y = int(label.item())
            score = float(np.max(amap))
            image_labels.append(y)
            image_scores.append(score)
            pixel_labels.append(mask.ravel().astype(np.int8))
            pixel_scores.append(amap.ravel().astype(np.float32))
            p = path[0] if isinstance(path, (list, tuple)) else str(path)
            img_bgr = cv2.imread(p, cv2.IMREAD_COLOR)
            if img_bgr is None:
                img_bgr = np.zeros((args.image_size, args.image_size, 3), np.uint8)
            else:
                img_bgr = cv2.resize(img_bgr, (args.image_size, args.image_size))
            stem = os.path.splitext(os.path.basename(p))[0]
            vis = None
            if (y == 1 and anomalies_left > 0) or (y == 0 and normals_left > 0):
                vis = _save_visual(img_bgr, amap, mask, out_visuals, stem)
                if y == 1:
                    anomalies_left -= 1
                else:
                    normals_left -= 1
            np.save(os.path.join(args.out, stem + "_anomaly_map.npy"), amap.astype(np.float32))
            rows.append({"id": stem, "image": p, "label": y, "score": score,
                         "mask_positive_pixels": int(mask.sum()), "visuals": vis})

    y_true = np.array(image_labels, dtype=int)
    s = np.array(image_scores, dtype=float)
    pix_true = np.concatenate(pixel_labels)
    pix_score = np.concatenate(pixel_scores)
    neg = s[y_true == 0]
    pos = s[y_true == 1]
    calib = {}
    if args.calib_json:
        with open(args.calib_json, encoding="utf-8-sig") as fh:
            calib = json.load(fh)
    threshold = (float(calib["image_threshold"]) if calib.get("image_threshold") is not None
                 else (float(np.percentile(neg, 95)) if len(neg) else None))
    neg_pix = pix_score[pix_true == 0]
    pos_pix = pix_score[pix_true == 1]
    pixel_threshold = (float(calib["pixel_threshold"]) if calib.get("pixel_threshold") is not None
                       else (float(np.percentile(neg_pix, 95)) if len(neg_pix) else None))
    threshold_source = "external_calib" if args.calib_json else "in_sample_normal_p95"

    def _safe_auc(y, score):
        try:
            return float(roc_auc_score(y, score))
        except ValueError:
            return None

    def _safe_ap(y, score):
        try:
            return float(average_precision_score(y, score))
        except ValueError:
            return None

    metrics = {
        "schema": "yuejian.image_anomaly.v2",
        "category": args.category,
        "dataset": category_dir,
        "dataset_path": args.dataset_path,
        "checkpoint": os.path.abspath(args.checkpoint),
        "checkpoint_sha256": _sha(args.checkpoint),
        "n_total": int(len(rows)), "n_images": int(len(rows)), "n_scored": int(len(rows)),
        "n_failed": 0, "failure_counts": {},
        "n_normal": int((y_true == 0).sum()),
        "n_anomalous": int((y_true == 1).sum()),
        "n_pos": int((y_true == 1).sum()), "n_neg": int((y_true == 0).sum()),
        "prevalence": round(float((y_true == 1).mean()), 8) if len(y_true) else None,
        "image_auroc": _safe_auc(y_true, s),
        "image_ap": _safe_ap(y_true, s),
        "pixel_auroc": _safe_auc(pix_true, pix_score),
        "pixel_ap": _safe_ap(pix_true, pix_score),
        "n_pos_pixels": int((pix_true == 1).sum()),
        "n_neg_pixels": int((pix_true == 0).sum()),
        "image_threshold_normal_p95": threshold,
        "pixel_threshold_normal_p95": pixel_threshold,
        "fpr_at_threshold": float((neg >= threshold).mean()) if threshold is not None and len(neg) else None,
        "miss_rate_at_threshold": float((pos < threshold).mean()) if threshold is not None and len(pos) else None,
        "pixel_fpr_at_threshold": float((neg_pix >= pixel_threshold).mean()) if pixel_threshold is not None and len(neg_pix) else None,
        "pixel_miss_rate_at_threshold": float((pos_pix < pixel_threshold).mean()) if pixel_threshold is not None and len(pos_pix) else None,
        "threshold_source": threshold_source,
        "calibration_split": args.calib_json or "same_test_split",
        "threshold_is_operational": True,
        "generalization_claim": bool(args.calib_json),
        "threshold_policy": ("external calibration JSON" if args.calib_json
                             else "normal-image / normal-pixel 95th percentile from the same real test split; operational only, not a generalization estimate"),
        "training": False,
    }
    with open(os.path.join(args.out, "metrics.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(metrics, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out, "per_image.jsonl"), "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
