import timm
import torch

# 1. 加载模型
model = timm.create_model('ghostnet_100', pretrained=True)
print(f"模型默认配置URL: {model.default_cfg.get('url', 'N/A')}")  # 查看权重来源

# 2. 加载其state_dict并检查其结构，确认其不含se. 或 se_module 等关键词
state_dict = model.state_dict()
se_present = any('se.' in key or 'se_module' in key for key in state_dict.keys())
print(f"模型中是否包含SE模块: {se_present}")  # 期望输出为 False

import timm
print(timm.list_models('*ghostnet*'))