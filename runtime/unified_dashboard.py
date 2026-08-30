#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
代号「归一」M3 — 统一状态仪表盘

一屏显示全部子系统状态 + 转真所需确切人类动作
"""

import json
import os
from datetime import datetime
from pathlib import Path


# 能力状态定义
CAPABILITY_STATUS = {
    # REAL — 已接线到运行时
    "REAL": {
        "color": "#22c55e",
        "bg": "#dcfce7",
        "label": "REAL",
        "description": "已接线到单一运行时",
    },
    # DORMANT — 知识保留，不计入活跃运行时
    "DORMANT": {
        "color": "#6b7280",
        "bg": "#f3f4f6",
        "label": "DORMANT",
        "description": "知识保留，未接线",
    },
    # SIMULATED — 诚实待机
    "SIMULATED": {
        "color": "#f59e0b",
        "bg": "#fef3c7",
        "label": "SIMULATED",
        "description": "诚实待机",
    },
    # PENDING — 等待外部条件
    "PENDING": {
        "color": "#3b82f6",
        "bg": "#dbeafe",
        "label": "PENDING",
        "description": "等待外部条件",
    },
}

# 完整能力清单
CAPABILITIES = {
    "主循环": {
        "patrol": {
            "status": "REAL",
            "wired": ["code_topography", "free_energy_engine", "cross_device_patrol"],
            "stage": "PatrolStage",
        },
        "draft": {
            "status": "REAL",
            "wired": ["graph_of_thoughts", "world_model_rollout", "reflexion_engine"],
            "stage": "DraftStage",
        },
        "verification": {
            "status": "REAL",
            "wired": ["formal_verification_gate", "operation_hierarchy",
                      "trust_consent_engine", "microscope_precision"],
            "stage": "VerificationStage",
        },
        "approval": {
            "status": "REAL",
            "wired": ["autonomy_ladder", "mission_control"],
            "stage": "ApprovalStage",
        },
        "commit": {
            "status": "REAL",
            "wired": ["xaf_atomic_commit", "hot_reloader"],
            "stage": "CommitStage",
        },
        "impact": {
            "status": "REAL",
            "wired": ["ab_harvest", "free_energy_reconciliation"],
            "stage": "ImpactStage",
        },
        "learning": {
            "status": "REAL",
            "wired": ["continual_tuning_pipeline", "memory_to_weights",
                      "page_index_retrieval", "operation_crucible"],
            "stage": "LearningStage",
        },
    },
    "插件": {
        "voice_companion": {
            "status": "REAL",
            "wired": ["affective_monitor", "companion_strategy_router",
                      "voice_affective_channel", "full_duplex_bargein",
                      "paralinguistic_engine"],
            "stage": "VoicePlugin",
        },
        "remote_body": {
            "status": "REAL",
            "wired": ["rustdesk_selfhosted_relay", "sandbox_computer_use_channel",
                      "human_supervision_takeover"],
            "stage": "RemoteBodyPlugin",
        },
        "supervision": {
            "status": "REAL",
            "wired": ["human_supervision_takeover", "autonomy_ladder", "pentagi_security"],
            "stage": "SupervisionPlugin",
        },
    },
    "训练": {
        "qwen_1_5b_lora": {
            "status": "REAL",
            "wired": ["operation_solidify"],
            "evidence": "m1_solidify_training_result.json",
        },
        "qwen_3b_qlora": {
            "status": "REAL",
            "wired": ["evolution_executor_3b"],
            "evidence": "m3_evolution_3b_result.json",
        },
        "gpt2_mechanism": {
            "status": "REAL",
            "wired": ["real_training"],
            "evidence": "m2_training_result.json",
        },
    },
}

# DORMANT 清单
DORMANT_CAPABILITIES = {
    "quantum_calibration": {
        "reason": "量子决策校准 — 概念验证，未成熟到可接线",
        "wake_condition": "量子决策理论成熟 + 实际部署需求",
    },
    "quantum_decision_field": {
        "reason": "量子决策场 — 数学框架有趣但无实际部署路径",
        "wake_condition": "多脑协同决策成为瓶颈",
    },
    "liquid_neural_adaptation": {
        "reason": "液体神经适应 — Neural ODE 实验，计算成本高",
        "wake_condition": "GPU 升级到 12GB+",
    },
    "liquid_adaptation_boundary": {
        "reason": "液体适应边界 — 依赖 liquid_neural_adaptation",
        "wake_condition": "liquid_neural_adaptation 转 REAL",
    },
    "faceswap_engine": {
        "reason": "引擎热交换 — 与 hot_reloader 功能重叠",
        "wake_condition": "需要同时管理 3+ 个推理后端",
    },
    "world_ontology": {
        "reason": "世界本体 — Palantir 风格，当前规模不需要",
        "wake_condition": "管理 10+ 个代码仓库",
    },
    "throughput_monitor": {
        "reason": "吞吐量监控 — 被 patrol 阶段覆盖",
        "wake_condition": "训练吞吐量成为瓶颈",
    },
    "unsloth_engine": {
        "reason": "Unsloth 引擎 — 依赖冲突未解决",
        "wake_condition": "torchao↔PyTorch 冲突解决",
    },
    "division_of_labor_config": {
        "reason": "分工配置 — 静态配置，非运行时组件",
        "wake_condition": "需要动态重配置",
    },
    "operation_reach_evidence_package": {
        "reason": "延伸验收包 — 一次性验收，非运行时",
        "wake_condition": "N/A",
    },
    "operation_resonance_integrated": {
        "reason": "共振集成 demo — 已被 voice_plugin 替代",
        "wake_condition": "N/A",
    },
    "real_behavior_bridge": {
        "reason": "真实行为桥 — 依赖真实 OS 事件",
        "wake_condition": "部署到真实用户机器",
    },
    "privacy_preserving_intervention": {
        "reason": "隐私保护干预 — 被 L1.5 安全闸覆盖",
        "wake_condition": "需要独立隐私干预策略",
    },
    "audio_privacy_audit": {
        "reason": "音频隐私审计 — 被 L1.5 安全闸覆盖",
        "wake_condition": "需要独立音频审计",
    },
    "omni_audio_architecture": {
        "reason": "全双工音频架构 — 需要真实音频硬件",
        "wake_condition": "麦克风 + 扬声器就绪",
    },
    "operation_solidify": {
        "reason": "固化操作 — 一次性操作，非运行时",
        "wake_condition": "N/A",
    },
    "real_executor_lora": {
        "reason": "实权 LoRA — 被 evolution_executor_3b 替代",
        "wake_condition": "N/A",
    },
    "evolution_deployment": {
        "reason": "进化部署 — 被 commit + learning 阶段覆盖",
        "wake_condition": "N/A",
    },
    "signal_to_furnace": {
        "reason": "信号入炉 — 数据管线，被 learning 阶段覆盖",
        "wake_condition": "需要独立数据管线",
    },
    "held_out_generalization": {
        "reason": "泛化验证 — 被 L2 排序覆盖",
        "wake_condition": "N/A",
    },
    "ab_harvest": {
        "reason": "A/B 收获 — 被 impact 阶段覆盖",
        "wake_condition": "N/A",
    },
    "free_energy_reconciliation": {
        "reason": "自由能调和 — 被 impact 阶段覆盖",
        "wake_condition": "N/A",
    },
    "patrol_radar": {
        "reason": "巡逻雷达 — 旧版，被 PatrolStage 替代",
        "wake_condition": "N/A",
    },
    "bounty_radar": {
        "reason": "赏金雷达 — 外部扫描，非运行时",
        "wake_condition": "需要赏金平台 API",
    },
    "crystallization_engine": {
        "reason": "结晶引擎 — 被 learning 阶段覆盖",
        "wake_condition": "N/A",
    },
    "impact_publisher": {
        "reason": "影响发布 — 外部通信，非运行时",
        "wake_condition": "需要外部发布渠道",
    },
    "proactive_watcher": {
        "reason": "主动监视 — 被 patrol 阶段覆盖",
        "wake_condition": "N/A",
    },
    "roundtable_demo": {
        "reason": "圆桌演示 — 演示代码，非运行时",
        "wake_condition": "N/A",
    },
    "xaf_service": {
        "reason": "XAF 服务 — 旧版服务入口",
        "wake_condition": "N/A",
    },
    "xaf_client": {
        "reason": "XAF 客户端 — 旧版客户端",
        "wake_condition": "N/A",
    },
    "xaf_cumora_bridge": {
        "reason": "XAF Cumora 桥 — 旧版桥接",
        "wake_condition": "N/A",
    },
    "xaf_e2e_test": {
        "reason": "XAF 端到端测试 — 旧版测试",
        "wake_condition": "N/A",
    },
    "e2e_test": {
        "reason": "E2E 测试 — 旧版测试",
        "wake_condition": "N/A",
    },
    "test_service": {
        "reason": "测试服务 — 旧版测试",
        "wake_condition": "N/A",
    },
    "test_ws": {
        "reason": "测试 WS — 旧版测试",
        "wake_condition": "N/A",
    },
    "test_sample": {
        "reason": "测试样本 — 旧版测试",
        "wake_condition": "N/A",
    },
    "check_port": {
        "reason": "端口检查 — 工具脚本",
        "wake_condition": "N/A",
    },
    "filter_results": {
        "reason": "过滤结果 — 工具脚本",
        "wake_condition": "N/A",
    },
    "agent_health_checker": {
        "reason": "健康检查 — 独立工具，非运行时",
        "wake_condition": "N/A",
    },
    "ledger_maintainer": {
        "reason": "账本维护 — 独立维护工具",
        "wake_condition": "N/A",
    },
}


def generate_dashboard() -> str:
    """生成统一仪表盘 HTML"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 统计
    total_real = sum(
        1 for group in CAPABILITIES.values()
        for cap in group.values()
        if cap["status"] == "REAL"
    )
    total_dormant = len(DORMANT_CAPABILITIES)
    total_simulated = sum(
        1 for group in CAPABILITIES.values()
        for cap in group.values()
        if cap["status"] == "SIMULATED"
    )
    total_pending = sum(
        1 for group in CAPABILITIES.values()
        for cap in group.values()
        if cap["status"] == "PENDING"
    )

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>XAF 统一状态仪表盘 — 代号「归一」</title>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #0f172a;
    color: #e2e8f0;
    padding: 20px;
    min-height: 100vh;
}}
.header {{
    text-align: center;
    padding: 30px 0;
    border-bottom: 1px solid #334155;
    margin-bottom: 30px;
}}
.header h1 {{
    font-size: 28px;
    color: #f8fafc;
    margin-bottom: 8px;
}}
.header .subtitle {{
    color: #94a3b8;
    font-size: 14px;
}}
.stats {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
    margin-bottom: 30px;
}}
.stat-card {{
    background: #1e293b;
    border-radius: 12px;
    padding: 20px;
    text-align: center;
    border: 1px solid #334155;
}}
.stat-card .number {{
    font-size: 36px;
    font-weight: 700;
    margin-bottom: 4px;
}}
stat-card .label {{
    font-size: 13px;
    color: #94a3b8;
}}
.section {{
    margin-bottom: 30px;
}}
.section-title {{
    font-size: 18px;
    font-weight: 600;
    margin-bottom: 16px;
    padding-bottom: 8px;
    border-bottom: 1px solid #334155;
}}
.capability-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 12px;
}}
.capability-card {{
    background: #1e293b;
    border-radius: 8px;
    padding: 14px;
    border: 1px solid #334155;
}}
.capability-card .name {{
    font-weight: 600;
    font-size: 14px;
    margin-bottom: 6px;
}}
.capability-card .wired {{
    font-size: 12px;
    color: #94a3b8;
    margin-bottom: 8px;
}}
.badge {{
    display: inline-block;
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 11px;
    font-weight: 600;
}}
.topology {{
    background: #1e293b;
    border-radius: 12px;
    padding: 20px;
    border: 1px solid #334155;
    margin-bottom: 30px;
}}
.topology-flow {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
    margin-top: 12px;
}}
.topology-node {{
    background: #334155;
    padding: 8px 14px;
    border-radius: 6px;
    font-size: 13px;
    font-weight: 500;
}}
.topology-arrow {{
    color: #64748b;
}}
.dormant-list {{
    background: #1e293b;
    border-radius: 12px;
    padding: 20px;
    border: 1px solid #334155;
}}
.dormant-item {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 10px 0;
    border-bottom: 1px solid #334155;
}}
.dormant-item:last-child {{
    border-bottom: none;
}}
.dormant-item .reason {{
    font-size: 13px;
    color: #94a3b8;
}}
.dormant-item .wake {{
    font-size: 12px;
    color: #64748b;
    font-style: italic;
}}
.footer {{
    text-align: center;
    padding: 20px;
    color: #64748b;
    font-size: 12px;
    border-top: 1px solid #334155;
    margin-top: 30px;
}}
</style>
</head>
<body>

<div class="header">
    <h1>🧬 XAF 统一状态仪表盘</h1>
    <div class="subtitle">代号「归一」— 从零件博物馆到单一活体 | 生成时间: {now}</div>
</div>

<div class="stats">
    <div class="stat-card">
        <div class="number" style="color: #22c55e">{total_real}</div>
        <div class="label">REAL (已接线)</div>
    </div>
    <div class="stat-card">
        <div class="number" style="color: #6b7280">{total_dormant}</div>
        <div class="label">DORMANT (休眠)</div>
    </div>
    <div class="stat-card">
        <div class="number" style="color: #f59e0b">{total_simulated}</div>
        <div class="label">SIMULATED (待机)</div>
    </div>
    <div class="stat-card">
        <div class="number" style="color: #3b82f6">{total_pending}</div>
        <div class="label">PENDING (等待)</div>
    </div>
</div>

<div class="topology">
    <div class="section-title">🔄 主循环拓扑</div>
    <div class="topology-flow">
        <div class="topology-node" style="background: #22c55e33; border: 1px solid #22c55e">巡逻</div>
        <span class="topology-arrow">→</span>
        <div class="topology-node" style="background: #22c55e33; border: 1px solid #22c55e">起草</div>
        <span class="topology-arrow">→</span>
        <div class="topology-node" style="background: #22c55e33; border: 1px solid #22c55e">验证</div>
        <span class="topology-arrow">→</span>
        <div class="topology-node" style="background: #22c55e33; border: 1px solid #22c55e">批准</div>
        <span class="topology-arrow">→</span>
        <div class="topology-node" style="background: #22c55e33; border: 1px solid #22c55e">提交</div>
        <span class="topology-arrow">→</span>
        <div class="topology-node" style="background: #22c55e33; border: 1px solid #22c55e">弹着点</div>
        <span class="topology-arrow">→</span>
        <div class="topology-node" style="background: #22c55e33; border: 1px solid #22c55e">学习</div>
    </div>
    <div style="margin-top: 16px; font-size: 13px; color: #94a3b8;">
        插件: <strong style="color: #e2e8f0">陪伴语音</strong> | 
        <strong style="color: #e2e8f0">远程躯体</strong> | 
        <strong style="color: #e2e8f0">监督接管</strong>
    </div>
</div>
"""

    # 各组能力
    for group_name, caps in CAPABILITIES.items():
        html += f'''
<div class="section">
    <div class="section-title">{group_name}</div>
    <div class="capability-grid">
'''
        for cap_name, cap_info in caps.items():
            status = cap_info["status"]
            status_def = CAPABILITY_STATUS[status]
            wired = ", ".join(cap_info.get("wired", []))
            html += f'''        <div class="capability-card">
            <div class="name">{cap_name}</div>
            <div class="wired">接线: {wired}</div>
            <span class="badge" style="background: {status_def['bg']}; color: {status_def['color']}">{status_def['label']}</span>
        </div>
'''
        html += '''    </div>
</div>
'''

    # DORMANT 清单
    html += '''
<div class="section">
    <div class="section-title">💤 DORMANT 清单（知识保留，不计入活跃运行时）</div>
    <div class="dormant-list">
'''
    for cap_name, info in DORMANT_CAPABILITIES.items():
        html += f'''        <div class="dormant-item">
            <div>
                <strong>{cap_name}</strong>
                <div class="reason">{info['reason']}</div>
            </div>
            <div class="wake">唤醒: {info['wake_condition']}</div>
        </div>
'''
    html += '''    </div>
</div>
'''

    # 转真动作清单
    html += '''
<div class="section">
    <div class="section-title">🎯 转真所需确切人类动作</div>
    <div class="dormant-list">
        <div class="dormant-item">
            <div>
                <strong>部署真实服务器</strong>
                <div class="reason">rustdesk_selfhosted_relay, sandbox_computer_use_channel 需要 VPS</div>
            </div>
            <div class="wake">租用 VPS 或准备内网机器</div>
        </div>
        <div class="dormant-item">
            <div>
                <strong>提供音频硬件</strong>
                <div class="reason">omni_audio_architecture, voice_affective_channel 需要麦克风+扬声器</div>
            </div>
            <div class="wake">USB 麦克风 + 扬声器</div>
        </div>
        <div class="dormant-item">
            <div>
                <strong>解决 Unsloth 依赖冲突</strong>
                <div class="reason">torchao↔PyTorch 版本冲突</div>
            </div>
            <div class="wake">等待上游修复或降级 PyTorch</div>
        </div>
        <div class="dormant-item">
            <div>
                <strong>升级 GPU 到 12GB+</strong>
                <div class="reason">liquid_neural_adaptation, 7B+ 模型训练</div>
            </div>
            <div class="wake">RTX 4090 / A100</div>
        </div>
    </div>
</div>
'''

    html += '''
<div class="footer">
    <p>代号「归一」— 禁止新增能力，只接线 | 未接线的诚实标 DORMANT</p>
    <p>账本即真相: capability_ledger.md 为唯一真相源</p>
</div>

</body>
</html>'''

    return html


def main():
    """生成仪表盘"""
    print("=" * 60)
    print("代号「归一」M3 — 统一状态仪表盘")
    print("=" * 60)

    html = generate_dashboard()

    output_path = "unified_dashboard.html"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"\n仪表盘已生成: {output_path}")
    print(f"文件大小: {len(html)} bytes")

    # 统计
    total_real = sum(
        1 for group in CAPABILITIES.values()
        for cap in group.values()
        if cap["status"] == "REAL"
    )
    total_dormant = len(DORMANT_CAPABILITIES)

    print(f"\n[统计]")
    print(f"  REAL (已接线): {total_real}")
    print(f"  DORMANT (休眠): {total_dormant}")
    print(f"  总计: {total_real + total_dormant}")

    return output_path


if __name__ == "__main__":
    main()
