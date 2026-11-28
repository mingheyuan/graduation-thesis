# 数据说明
- **仅使用自行合成的脱敏数据**，禁止放入任何真实个人信息或企业内网资料。
- 计划 schema：`id, scenario, topology, channel, text/trace, sensitive_spans, leak_type(direct|inferred|none), label`
- 目标：≥300 条，覆盖 3 种拓扑 × 5 类通道，含“逐条无害、拼接泄露”样例。
