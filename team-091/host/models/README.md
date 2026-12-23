# 原厂 OV2 A 模型资产 / Original upstream assets

这些文件字节与作者在 [Hugging Face 固定版本 7cd4c5a](https://huggingface.co/lokutor-ai/oido-v2-realtime-int4/tree/7cd4c5a5e942e691a572000b1952386c9fad5c80) 公开的文件 SHA-256 相同。保留上游 [模型卡](../licenses/OIDO_MODEL_CARD.md)、[NOTICE](../licenses/NOTICE)、[商业条款说明](../licenses/COMMERCIAL.md)；作者 Lokutor / Hashing Works, S.L.L.，基座 NVIDIA NeMo，原始来源见模型卡。模型卡明确列 CC BY-SA 4.0，分词器来自 NVIDIA（CC BY 4.0）；[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。另一个较新 GitHub 源码 NOTICE 对之后发布副本有 non-commercial/商业授权条款，并说明早期发布副本延续原许可证。本目录保留原厂公开版本与原始声明，不修改模型。用于项目研发测试并不能自动证明产品商用合规；出货前核对这一确切副本及引擎授权。

原厂下载备用：
```powershell
hf download lokutor-ai/oido-v2-realtime-int4 oido_v2a.tnm oido_v2.tlm tokenizer.model --revision 7cd4c5a5e942e691a572000b1952386c9fad5c80 --local-dir models
``

执行 run_wav.py 时会验证三个模型 SHA256，任何一个不符立即拒绝。
