"""Decode, verify, run the pinned detector and write an offline contact sheet."""
import html
import json
from pathlib import Path

from qualification.common import read_json
from qualification.vision import CONFIG, fingerprint
from .capture import check, verify


def make_report(folder, model):
    info = verify(folder, decode=True)
    check(fingerprint(model) == read_json(CONFIG)["weights_sha256"], "Model file does not match")
    from qualification.inference import InspectionEngine
    engine = InspectionEngine(CONFIG, weights=model.resolve())
    frames = []
    for frame in info["frames"]:
        result = engine.inspect_image((folder / frame["file"]).resolve(), frame["station"])
        check(result["image_sha256"] == frame["sha256"], "Input changed during inference")
        frames.append(dict(station=frame["station"], file=frame["file"], sha256=frame["sha256"],
                           image_size=result["image_size"], detections=result["detections"],
                           status="PENDING"))
    data = dict(schema="bench-report/1", session=info["session"], source=info["source"],
                model_sha256=fingerprint(model), confidence=engine.config["confidence_threshold"],
                frames=frames)
    if "recording" in info:
        data["recording"] = info["recording"]
    for dest, text in (("detections.json", json.dumps(data, indent=2) + "\n"),
                       ("inspection.html", page(data))):
        temp = folder / (dest + ".part")
        temp.write_text(text, encoding="utf-8")
        temp.replace(folder / dest)
    return data


def page(data):
    cards = []
    for i, f in enumerate(data["frames"]):
        detail = f' · 帧 {data["recording"]["indices"][i]}' if "recording" in data else ""
        w, h = f["image_size"]["width"], f["image_size"]["height"]
        overlays = []
        for box in f["detections"]:
            x, y, x2, y2 = box["bbox"]
            overlays.append(f'<rect x="{x}" y="{y}" width="{x2-x}" height="{y2-y}"/>'
                            f'<text x="{x+2}" y="{max(y-4,24)}">{box["confidence"]:.2f}</text>')
        cards.append(f"""<article><h2>{f['station']}　{len(f['detections'])} 个候选</h2>
          <figure><img src="{f['file']}" alt="{f['station']}"><svg viewBox="0 0 {w} {h}">
          {''.join(overlays)}</svg></figure><p>{w} × {h} px{detail}　待人工复核</p></article>""")
    source = {"pi": "Pi CSI 相机", "usb": "USB 摄像头", "files": "本地文件导入", "video": "本地录像抽帧"}[data["source"]]
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>RGB 任务舱采集记录</title><style>
    body{margin:5vw auto;background:#f2f5f7;color:#132d41;font:16px system-ui;max-width:1280px;padding:20px}
    h1{letter-spacing:-1px}p{color:#435e6d;overflow-wrap:anywhere}h2{font-size:17px}
    main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr));gap:18px}
    article{background:white;padding:16px;border-radius:14px}figure{position:relative;margin:0}
    img{width:100%;display:block}svg{position:absolute;inset:0;width:100%;height:100%}
    rect{stroke:#1fffd2;fill:none;stroke-width:2;vector-effect:non-scaling-stroke}
    text{font:bold 26px system-ui;fill:white;stroke:#152733;stroke-width:4;paint-order:stroke}
    </style><h1>RGB 任务舱采集记录</h1>""" + (
        f"<p>{source}　会话 {html.escape(data['session'])}　车辆检测阈值 {data['confidence']}</p>"
        + "<main>" + "".join(cards) + "</main></html>")
