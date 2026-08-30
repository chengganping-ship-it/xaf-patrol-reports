#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
代号「出道」M1 — 统一运行时常驻 daemon

功能:
- 定时调度主循环（默认每小时）
- 崩溃自启（最多 3 次重试）
- 日志持久化到 xaf_daemon.log
- 存活证明写入 xaf_daemon_heartbeat.json

铁律:
- daemon 崩溃必须自启并留日志
- 未获批准不提交
- 所有行动必须走统一运行时
"""

import os
import sys
import json
import time
import signal
import logging
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

# 添加项目路径
PROJECT_DIR = Path(__file__).parent
sys.path.insert(0, str(PROJECT_DIR))


# ═══════════════════════════════════════════════════════════
# 配置
# ═══════════════════════════════════════════════════════════

DAEMON_CONFIG = {
    "name": "xaf_daemon",
    "version": "1.0.0",
    "cycle_interval_seconds": 3600,  # 1 小时
    "max_crash_retries": 3,
    "crash_retry_delay_seconds": 30,
    "log_file": "xaf_daemon.log",
    "heartbeat_file": "xaf_daemon_heartbeat.json",
    "pid_file": "xaf_daemon.pid",
    "trace_file": "xaf_daemon_trace.jsonl",
}


# ═══════════════════════════════════════════════════════════
# 日志配置
# ═══════════════════════════════════════════════════════════

def setup_logging(log_file: str) -> logging.Logger:
    """配置持久日志"""
    logger = logging.getLogger("xaf_daemon")
    logger.setLevel(logging.DEBUG)

    # 文件 handler
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)

    # 控制台 handler
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)

    # 格式
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    fh.setFormatter(fmt)
    ch.setFormatter(fmt)

    logger.addHandler(fh)
    logger.addHandler(ch)

    return logger


# ═══════════════════════════════════════════════════════════
# 心跳/存活证明
# ═══════════════════════════════════════════════════════════

class Heartbeat:
    """存活证明"""

    def __init__(self, heartbeat_file: str):
        self.file = Path(heartbeat_file)

    def update(self, status: str, details: Dict[str, Any] = None):
        data = {
            "timestamp": datetime.now().isoformat(),
            "status": status,
            "pid": os.getpid(),
            "details": details or {},
        }
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        return data

    def get(self) -> Optional[Dict]:
        if not self.file.exists():
            return None
        with open(self.file, "r", encoding="utf-8") as f:
            return json.load(f)


# ═══════════════════════════════════════════════════════════
# Trace 持久化
# ═══════════════════════════════════════════════════════════

class TraceWriter:
    """追加写入端到端 trace"""

    def __init__(self, trace_file: str):
        self.file = Path(trace_file)

    def append(self, record: Dict[str, Any]):
        with open(self.file, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


# ═══════════════════════════════════════════════════════════
# Daemon 主体
# ═══════════════════════════════════════════════════════════

class XAFDaemon:
    """
    XAF 统一运行时常驻 daemon

    唯一入口，替代所有散落的值班循环。
    """

    def __init__(self, config: Dict[str, Any] = None):
        self.config = {**DAEMON_CONFIG, **(config or {})}
        self.logger = setup_logging(self.config["log_file"])
        self.heartbeat = Heartbeat(self.config["heartbeat_file"])
        self.trace_writer = TraceWriter(self.config["trace_file"])
        self.crash_count = 0
        self.cycle_count = 0
        self.running = False

        # 注册信号处理
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)

    def _handle_signal(self, signum, frame):
        """优雅退出"""
        self.logger.info(f"收到信号 {signum}，优雅退出...")
        self.running = False
        self.heartbeat.update("SHUTDOWN", {
            "reason": f"signal_{signum}",
            "cycles_completed": self.cycle_count,
        })

    def start(self):
        """启动 daemon"""
        self.running = True
        self.crash_count = 0

        self.logger.info("=" * 60)
        self.logger.info(f"XAF Daemon v{self.config['version']} 启动")
        self.logger.info(f"PID: {os.getpid()}")
        self.logger.info(f"循环间隔: {self.config['cycle_interval_seconds']}s")
        self.logger.info(f"最大重试: {self.config['max_crash_retries']}")
        self.logger.info("=" * 60)

        self.heartbeat.update("STARTED", {
            "pid": os.getpid(),
            "config": self.config,
        })

        # 写入 PID 文件
        pid_file = Path(self.config["pid_file"])
        pid_file.write_text(str(os.getpid()))

        try:
            self._main_loop()
        except KeyboardInterrupt:
            self.logger.info("用户中断")
        except Exception as e:
            self.logger.critical(f"主循环异常退出: {e}")
            self.logger.critical(traceback.format_exc())
        finally:
            self._cleanup()

    def _main_loop(self):
        """主循环"""
        while self.running:
            self.cycle_count += 1
            cycle_start = time.time()

            self.logger.info(f"\n{'='*40}")
            self.logger.info(f"周期 #{self.cycle_count} 开始")
            self.logger.info(f"{'='*40}")

            try:
                self._run_single_cycle()
                self.crash_count = 0  # 成功则重置
            except Exception as e:
                self.crash_count += 1
                self.logger.error(f"周期 #{self.cycle_count} 失败: {e}")
                self.logger.error(traceback.format_exc())

                if self.crash_count >= self.config["max_crash_retries"]:
                    self.logger.critical(f"连续 {self.crash_count} 次失败，退出")
                    self.heartbeat.update("CRITICAL", {
                        "error": str(e),
                        "consecutive_failures": self.crash_count,
                    })
                    break

                self.logger.info(
                    f"{self.config['crash_retry_delay_seconds']}s 后重试 "
                    f"({self.crash_count}/{self.config['max_crash_retries']})"
                )
                time.sleep(self.config["crash_retry_delay_seconds"])
                continue

            # 计算下次运行时间
            elapsed = time.time() - cycle_start
            sleep_time = max(0, self.config["cycle_interval_seconds"] - elapsed)

            self.logger.info(f"周期 #{self.cycle_count} 完成，耗时 {elapsed:.1f}s")
            if sleep_time > 0:
                self.logger.info(f"下次运行: {sleep_time:.0f}s 后")

            # 分段 sleep 以便快速响应退出
            sleep_end = time.time() + sleep_time
            while self.running and time.time() < sleep_end:
                time.sleep(min(1, sleep_end - time.time()))

    def _run_single_cycle(self):
        """运行单个周期 — 走统一运行时"""
        from unified_runtime import UnifiedRuntime

        runtime = UnifiedRuntime()
        result = runtime.run_cycle(target="external")

        # 写入 trace
        self.trace_writer.append({
            "cycle_id": result.get("cycle_id"),
            "timestamp": datetime.now().isoformat(),
            "result": result,
        })

        # 更新心跳
        self.heartbeat.update("RUNNING", {
            "cycle_id": result.get("cycle_id"),
            "cycle_number": self.cycle_count,
            "status": result.get("status"),
        })

        return result

    def run_once(self):
        """运行单个周期并退出（用于手动触发/测试）"""
        self.logger.info("单次运行模式")
        self.heartbeat.update("MANUAL_RUN")

        try:
            result = self._run_single_cycle()
            self.trace_writer.append({
                "cycle_id": result.get("cycle_id"),
                "timestamp": datetime.now().isoformat(),
                "result": result,
                "mode": "manual",
            })
            return result
        except Exception as e:
            self.logger.error(f"单次运行失败: {e}")
            self.logger.error(traceback.format_exc())
            self.heartbeat.update("MANUAL_FAILED", {"error": str(e)})
            raise

    def _cleanup(self):
        """清理"""
        self.logger.info("Daemon 清理中...")
        self.heartbeat.update("STOPPED", {
            "total_cycles": self.cycle_count,
            "timestamp": datetime.now().isoformat(),
        })

        pid_file = Path(self.config["pid_file"])
        if pid_file.exists():
            pid_file.unlink()

        self.logger.info("Daemon 已停止")


# ═══════════════════════════════════════════════════════════
# 存活证明工具
# ═══════════════════════════════════════════════════════════

def check_survival() -> Dict[str, Any]:
    """检查 daemon 存活状态"""
    heartbeat_file = Path(DAEMON_CONFIG["heartbeat_file"])
    pid_file = Path(DAEMON_CONFIG["pid_file"])

    result = {
        "timestamp": datetime.now().isoformat(),
        "alive": False,
        "heartbeat": None,
        "pid": None,
    }

    if heartbeat_file.exists():
        with open(heartbeat_file, "r") as f:
            result["heartbeat"] = json.load(f)

    if pid_file.exists():
        pid = int(pid_file.read_text().strip())
        result["pid"] = pid
        # 检查进程是否存活
        try:
            os.kill(pid, 0)
            result["alive"] = True
        except OSError:
            result["alive"] = False

    return result


# ═══════════════════════════════════════════════════════════
# 入口
# ═══════════════════════════════════════════════════════════

def main():
    import argparse

    parser = argparse.ArgumentParser(description="XAF Unified Runtime Daemon")
    parser.add_argument(
        "command",
        choices=["start", "stop", "status", "once"],
        help="命令: start(常驻), once(单次), status(状态), stop(停止)"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=DAEMON_CONFIG["cycle_interval_seconds"],
        help="循环间隔秒数",
    )

    args = parser.parse_args()

    if args.command == "start":
        config = {**DAEMON_CONFIG, "cycle_interval_seconds": args.interval}
        daemon = XAFDaemon(config)
        daemon.start()

    elif args.command == "once":
        daemon = XAFDaemon()
        result = daemon.run_once()
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

    elif args.command == "status":
        survival = check_survival()
        print(json.dumps(survival, ensure_ascii=False, indent=2))

    elif args.command == "stop":
        pid_file = Path(DAEMON_CONFIG["pid_file"])
        if pid_file.exists():
            pid = int(pid_file.read_text().strip())
            os.kill(pid, signal.SIGTERM)
            print(f"已发送 SIGTERM 到 PID {pid}")
        else:
            print("Daemon 未运行（无 PID 文件）")


if __name__ == "__main__":
    main()
