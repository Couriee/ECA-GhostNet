import torch
import timm
from GhostNetV1_se import GhostNetV1  # 改成你的 eca 版本


def count_pretrained_layers(model, pretrained_state_dict, model_name="GhostNet"):
    model_dict = model.state_dict()
    matched = 0
    shape_mismatch_keys = []
    missing_keys = []
    unexpected_keys = []

    for k, v in pretrained_state_dict.items():
        if k in model_dict:
            if model_dict[k].shape == v.shape:
                matched += 1
            else:
                shape_mismatch_keys.append(f"{k} (预训练{v.shape} -> 模型{model_dict[k].shape})")
        else:
            unexpected_keys.append(k)

    for k in model_dict.keys():
        if k not in pretrained_state_dict:
            missing_keys.append(k)

    total_layers = len(model_dict)
    print("=" * 60)
    print(f"模型名称: {model_name}")
    print(f"你的模型总层数:        {total_layers}")
    print(f"预训练权重总层数:      {len(pretrained_state_dict)}")  # ← 新增，方便对比
    print(f"成功匹配并加载的层数:  {matched}")
    print(f"因形状不匹配跳过的层:  {len(shape_mismatch_keys)}")
    print(f"模型独有层(新增/未继承): {len(missing_keys)}")        # ← ECA 层应该在这里
    print(f"预训练多余层:          {len(unexpected_keys)}")
    print("=" * 60)

    if shape_mismatch_keys:
        print("\n形状不匹配的层 (前5个):")
        for key in shape_mismatch_keys[:5]:
            print(f"  - {key}")

    if missing_keys:
        print(f"\n模型独有层，需随机初始化 (共{len(missing_keys)}个，前10个):")
        for key in missing_keys[:10]:
            print(f"  - {key}")

    if unexpected_keys:
        print("\n预训练权重中多余的层 (前5个):")
        for key in unexpected_keys[:5]:
            print(f"  - {key}")

    return total_layers, matched, missing_keys, shape_mismatch_keys, unexpected_keys


if __name__ == "__main__":
    model = GhostNetV1(num_classes=1000)  # 类别数必须是1000才能和预训练对齐
    pretrained_model = timm.create_model('ghostnet_100', pretrained=True)
    pretrained_state_dict = pretrained_model.state_dict()



    count_pretrained_layers(model, pretrained_state_dict, model_name="GhostNetV1_ECA")