"""Jev API客户端；导入模块不会读取密钥或发送请求。"""

import argparse
import json
import math
import hashlib
import os
import sys
import time
from copy import deepcopy
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from app.JEV.rules import QUESTIONS, RULES_VERSION


def load_config():
    load_dotenv(ROOT / "app" / ".env")
    config = {
        "api_key": os.getenv("DEFAPI_API_KEY", "").strip(),
        "endpoint": os.getenv("JEV_ENDPOINT", "").strip(),
        "model": os.getenv("JEV_MODEL", "").strip(),
    }
    if not all(config.values()):
        raise ValueError("请检查DEFAPI_API_KEY、JEV_ENDPOINT和JEV_MODEL")
    return config


def read_probability(body, name):
    if not isinstance(body, dict) or not isinstance(body.get("answers"), dict):
        raise ValueError("缺少有效answers")
    answer = body["answers"].get(name)
    if not isinstance(answer, dict) or answer.get("type") != "noul":
        raise ValueError("回答缺失或类型错误")
    value = answer.get("noul")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("概率必须为数字")
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("概率超出范围")
    return float(value)


def build_payload(model, message, history):
    return {
        "model": model,
        "state": json.dumps(
            {"current_message": message, "history": history}, ensure_ascii=False
        ),
        "questions": deepcopy(QUESTIONS),
    }


def request_decision(client, endpoint, model, message, history):
    """不重试。校验失败或网络异常交给调用方处理，不能默认为无需工具。"""
    response = client.post(endpoint, json=build_payload(model, message, history))
    response.raise_for_status()
    body = response.json()
    probabilities = {name: read_probability(body, name) for name in QUESTIONS}
    return {
        "http_status": response.status_code,
        "probabilities": probabilities,
        "response": body,
    }


def validate_history(history):
    if not isinstance(history, list):
        raise ValueError("历史必须是消息列表")
    for item in history:
        if (not isinstance(item, dict)
                or item.get("role") not in {"user", "assistant"}
                or not isinstance(item.get("content"), str)
                or not item["content"].strip()):
            raise ValueError("历史消息须包含user/assistant角色及非空content")
    return [{"role": item["role"], "content": item["content"]} for item in history]


def load_cases(path):
    cases, ids = [], set()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        case = json.loads(line)
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id.strip() or case_id in ids:
            raise ValueError("用例编号缺失或重复")
        if not isinstance(case.get("message"), str) or not case["message"].strip():
            raise ValueError(f"{case_id}消息无效")
        expected = case.get("expected")
        if (not isinstance(expected, dict) or set(expected) != set(QUESTIONS)
                or any(type(value) is not bool for value in expected.values())):
            raise ValueError(f"{case_id}预期标签必须包含两个布尔值")
        case["history"] = validate_history(case.get("history", []))
        ids.add(case_id)
        cases.append(case)
    if not cases:
        raise ValueError("题集为空")
    return cases


def summarize(records):
    good = [r for r in records if r["status"] == "success"]
    report = {"attempted": len(records), "valid": len(good),
              "errors": len(records) - len(good),
              "exact_match_rate": (sum(r["predicted"] == r["expected"] for r in good)
                                   / len(good) if good else None), "labels": {}}
    for name in QUESTIONS:
        tp = sum(r["expected"][name] and r["predicted"][name] for r in good)
        fn = sum(r["expected"][name] and not r["predicted"][name] for r in good)
        fp = sum(not r["expected"][name] and r["predicted"][name] for r in good)
        tn = len(good) - tp - fn - fp
        report["labels"][name] = {
            "tp": tp, "fn": fn, "fp": fp, "tn": tn,
            "recall": tp / (tp + fn) if tp + fn else None,
            "precision": tp / (tp + fp) if tp + fp else None,
            "false_positive_rate": fp / (fp + tn) if fp + tn else None,
        }
    latencies = sorted(r["latency_seconds"] for r in records)
    report["mean_latency_seconds"] = (sum(latencies) / len(latencies)
                                      if latencies else None)
    report["p95_latency_seconds"] = (latencies[math.ceil(.95 * len(latencies)) - 1]
                                     if latencies else None)
    return report


def run_batch(cases, path, threshold):
    config = load_config()
    output = ROOT / "evals" / (
        "jev-batch-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".jsonl"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    records = []
    with output.open("x", encoding="utf-8") as file:
        with httpx.Client(
            headers={"Authorization": f"Bearer {config['api_key']}"},
            timeout=httpx.Timeout(20.0, connect=5.0),
        ) as client:
            for case in cases:
                record = dict(case, rules_version=RULES_VERSION,
                              questions=deepcopy(QUESTIONS), dataset_sha256=digest,
                              requested_model=config["model"],
                              timestamp=datetime.now().astimezone().isoformat(),
                              diagnostic_threshold=threshold)
                started = time.perf_counter()
                try:
                    result = request_decision(client, config["endpoint"], config["model"],
                                              case["message"], case["history"])
                    record.update(result)
                    record["status"] = "success"
                    record["predicted"] = {name: value >= threshold
                                           for name, value in result["probabilities"].items()}
                    record["matched"] = record["predicted"] == case["expected"]
                    print(case["id"], result["probabilities"], "匹配:", record["matched"])
                except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
                    record.update(status="error", error_type=type(error).__name__)
                    if isinstance(error, httpx.HTTPStatusError):
                        record["http_status"] = error.response.status_code
                    print(case["id"], "请求或返回异常，不自动重试")
                record["latency_seconds"] = time.perf_counter() - started
                file.write(json.dumps(record, ensure_ascii=False) + "\n")
                file.flush()
                records.append(record)
    report = summarize(records)
    report.update(rules_version=RULES_VERSION, dataset_sha256=digest,
                  diagnostic_threshold=threshold,
                  note="开发回归集；分类指标仅统计有效返回，失败单列；非生产阈值")
    summary_path = output.with_suffix(".summary.json")
    with summary_path.open("x", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("逐题结果：", output)
    print("汇总：", summary_path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="执行请求，可能消耗额度；不自动重试")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--message", default=None)
    mode.add_argument("--batch", type=Path, help="固定路由题集JSONL；每题一次请求")
    parser.add_argument("--threshold", type=float, default=0.5, help="仅批量离线诊断分界")
    history_args = parser.add_mutually_exclusive_group()
    history_args.add_argument("--history-user", help="上一条客户消息，用于简单省略追问测试")
    history_args.add_argument("--history-file", type=Path, help="完整历史JSON文件，包含role和content")
    args = parser.parse_args()
    if args.batch:
        if args.history_user is not None or args.history_file is not None:
            parser.error("批量模式从题集读取历史，不接受单条历史参数")
        if not math.isfinite(args.threshold) or not 0 <= args.threshold <= 1:
            parser.error("分界须在0到1之间")
        try:
            cases = load_cases(args.batch)
        except (OSError, ValueError, AttributeError, TypeError) as error:
            parser.error(f"题集无效：{error}")
        print("规则版本：", RULES_VERSION)
        for case in cases:
            print(case["id"], case["message"], case["expected"])
        print(f"共{len(cases)}题；实际执行会发送{len(cases)}次请求。")
        if args.run:
            run_batch(cases, args.batch, args.threshold)
        else:
            print("仅预览，没有读取密钥或调用API；添加 --run 执行。")
        return
    if args.message is None:
        args.message = "七寸直剪是多少厘米？"
    try:
        history = []
        if args.history_file:
            history = json.loads(args.history_file.read_text(encoding="utf-8-sig"))
        elif args.history_user is not None:
            history = [{"role": "user", "content": args.history_user}]
        history = validate_history(history)
        if not args.message.strip():
            raise ValueError("当前消息不能为空")
    except (OSError, ValueError) as error:
        parser.error(f"输入无效：{error}")
    if not args.run:
        print("规则版本：", RULES_VERSION)
        print(json.dumps(build_payload("<JEV_MODEL>", args.message, history),
                         ensure_ascii=False, indent=2))
        print("仅预览；添加 --run 才会读取配置并发送请求。")
        return
    config = load_config()
    output = ROOT / "evals" / (
        "jev-single-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".jsonl"
    )
    record = {
        "timestamp": datetime.now().astimezone().isoformat(),
        "rules_version": RULES_VERSION,
        "requested_model": config["model"],
        "message": args.message,
        "history": history,
        "questions": deepcopy(QUESTIONS),
    }
    # 先确认结果文件可以创建，再发送请求，避免计费后无处保存。
    output.parent.mkdir(parents=True, exist_ok=True)
    file = output.open("x", encoding="utf-8")
    started = time.perf_counter()
    try:
        with httpx.Client(
            headers={"Authorization": f"Bearer {config['api_key']}"},
            timeout=httpx.Timeout(20.0, connect=5.0),
        ) as client:
            result = request_decision(client, config["endpoint"], config["model"],
                                      args.message, history)
        record.update(result)
        record["status"] = "success"
        print("HTTP状态码：", result["http_status"])
        print(json.dumps(result["response"], ensure_ascii=False, indent=2))
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        record.update({"status": "error", "error_type": type(error).__name__})
        if isinstance(error, httpx.HTTPStatusError):
            record["http_status"] = error.response.status_code
        print("请求或返回异常：", type(error).__name__, "；未自动重试。")
    finally:
        record["latency_seconds"] = time.perf_counter() - started
        with file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
        print("结果文件：", output)


if __name__ == "__main__":
    main()
