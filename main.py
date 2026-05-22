import copy
import torch
import torch.nn as nn
import torch.backends.cudnn as cudnn
from torch.utils.data import DataLoader
import os
import timm
import random
import numpy as np
import time
from pathlib import Path
from torch.utils.tensorboard import SummaryWriter

from dataset import build_dataset
from GhostNetV1_eca import GhostNetV1

ttype = "eca"  # "cbam" | "se" | "eca" | "none"

# ==================== 【火焰烟雾分类】 ====================
# DATA_PATH = r"/root/sheji/dataset/FIRE-SMOKE-DATASET"
# DATA_PATH = r"./dataset/FIRE-SMOKE-DATASET"

# DATA_SET = "FIRE_SMOKE"
DATA_PATH = r"./dataset/Fire Detection_split"
DATA_SET = "FIRE_SMOKE_PRESPLIT"

INPUT_SIZE = 224
BATCH_SIZE = 64
EPOCHS = 120

LR = 0.001  #0.0001
WEIGHT_DECAY = 0.0001

OUTPUT_DIR = f"./——————fin————————new_codex_{ttype}_new_120__2"
DEVICE = "cuda"
NUM_WERS = 12
SEED = 42

PRETRAINED_PATH = "./300_act31_mobilenetv3_large.pth"

FREEZE_LAYERS = False
FREEZE_RATIO = 0
# ==================================================================
###大修改在下面  set_seed

def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    cudnn.deterministic = False     #反了
    cudnn.benchmark = True          #反了


def load_pretrained_weights(model, pretrained_path, strict=False):
    if not pretrained_path or not os.path.exists(pretrained_path):
        print(f"警告: 预训练文件不存在，使用随机初始化")
        return model

    print(f"加载预训练权重: {pretrained_path}")
    pretrained_dict = torch.load(pretrained_path, map_location='cpu')

    if 'model_state_dict' in pretrained_dict:
        pretrained_dict = pretrained_dict['model_state_dict']
    elif 'state_dict' in pretrained_dict:
        pretrained_dict = pretrained_dict['state_dict']

    model_dict = model.state_dict()
    filtered_dict = {}
    skipped_layers = []

    for k, v in pretrained_dict.items():
        if k in model_dict:
            if model_dict[k].shape == v.shape:
                filtered_dict[k] = v
            else:
                skipped_layers.append(f"{k} (shape mismatch: {v.shape} vs {model_dict[k].shape})")
        else:
            skipped_layers.append(f"{k} (not in model)")

    model_dict.update(filtered_dict)
    model.load_state_dict(model_dict, strict=False)

    print(f"成功加载 {len(filtered_dict)} 层权重")
    if skipped_layers:
        print(f"跳过的层: {skipped_layers[:5]}..." if len(skipped_layers) > 5 else f"跳过的层: {skipped_layers}")

    return model


def create_model_with_pretrained(num_classes, pretrained_path, freeze_layers=False, freeze_ratio=0):
    model = GhostNetV1(num_classes=num_classes)
    
    for name, p in model.named_parameters():
        print(name)
    
    # model = load_pretrained_weights(model, pretrained_path, strict=False)
    model = timm.create_model('ghostnet_100', pretrained=True)
    if freeze_layers and freeze_ratio > 0:
        all_layers = list(model.parameters())
        freeze_num = int(len(all_layers) * freeze_ratio)
        for i, param in enumerate(all_layers):
            if i < freeze_num:
                param.requires_grad = False
        trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
        total_params = sum(p.numel() for p in model.parameters())
        print(f"冻结前 {freeze_ratio*100:.0f}% 的层")
        print(f"可训练参数: {trainable_params:,} / {total_params:,} ({100*trainable_params/total_params:.1f}%)")
    else:
        print("所有层均可训练")

    return model


def train_one_epoch(model, loader, criterion, optimizer, device, grad_clip=1.0):
    model.train()
    loss_sum, acc_sum, total = 0, 0, 0
    for img, lab in loader:
        img, lab = img.to(device), lab.to(device)
        optimizer.zero_grad()
        out = model(img)
        loss = criterion(out, lab)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
        optimizer.step()
        loss_sum += loss.item()
        acc_sum += (out.argmax(1) == lab).sum().item()
        total += lab.size(0)
    return loss_sum / len(loader), 100 * acc_sum / total


@torch.no_grad()
def test(model, loader, criterion, device):
    model.eval()
    loss_sum, acc_sum, total = 0, 0, 0
    for img, lab in loader:
        img, lab = img.to(device), lab.to(device)
        out = model(img)
        loss = criterion(out, lab)
        loss_sum += loss.item()
        acc_sum += (out.argmax(1) == lab).sum().item()
        total += lab.size(0)
    return loss_sum / len(loader), 100 * acc_sum / total


def get_param_groups(model, attn_type: str = "none"):
    attn_keys_map = {
        "cbam": ['fc1', 'fc2', 'sp_conv'],
        "se":   ['se.se', 'se_scale'],
        "eca":  [],
         "cbam": ['channel_att.mlp', 'spatial_att.conv'],   
         }
    attn_keys = attn_keys_map.get(attn_type, [])
    attn_param_ids = set()
    if attn_type == "eca":
        for module in model.modules():
            if module.__class__.__name__ == "ECAModule":
                attn_param_ids.update(id(p) for p in module.parameters())
    elif attn_type == "se":
        for module in model.modules():
            if module.__class__.__name__ == "SeModule":
                attn_param_ids.update(id(p) for p in module.parameters())

    attn_params, base_params = [], []
    for name, p in model.named_parameters():
        if id(p) in attn_param_ids or (attn_keys and any(k in name for k in attn_keys)):
            attn_params.append(p)
        else:
            base_params.append(p)

    print(f"[{attn_type.upper()}] 注意力参数量: {sum(p.numel() for p in attn_params):,}")
    print(f"[{attn_type.upper()}] 骨干参数量:   {sum(p.numel() for p in base_params):,}")

    attn_lr_map = {"cbam": 2e-4, "se": 2e-4, "eca": 2e-4, "none": 1e-4}
    attn_lr = attn_lr_map.get(attn_type, 5e-4)

    if not attn_params:
        return [{'params': base_params, 'lr': 1e-4}]

    return [
        {'params': base_params, 'lr': 1e-4},
        {'params': attn_params, 'lr': attn_lr},
    ]


class EarlyStopping:
    def __init__(self, patience=15, min_delta=0.001):
        self.patience = patience
        self.min_delta = min_delta
        self.best = 0
        self.counter = 0
        self.stop = False

    def step(self, acc):
        if acc > self.best + self.min_delta:
            self.best = acc
            self.counter = 0
        else:
            self.counter += 1
            if self.counter >= self.patience:
                self.stop = True


def main():
    set_seed(SEED)
    Path(OUTPUT_DIR).mkdir(exist_ok=True)

    log_file = open(os.path.join(OUTPUT_DIR, "train_log.txt"), "w", encoding="utf-8")
    writer = SummaryWriter(os.path.join(OUTPUT_DIR, "tensorboard"))

    print("=" * 60)
    print(f"火焰烟雾分类训练 [{ttype.upper()}]")
    print("=" * 60)
    print(f"预训练模型: {PRETRAINED_PATH if PRETRAINED_PATH else '无（随机初始化）'}")
    print(f"学习率: {LR}  | 注意力类型: {ttype.upper()}")
    print(f"设备: {DEVICE}")
    print("=" * 60)

    class Args:
        pass

    args = Args()
    args.data_path = DATA_PATH
    args.data_set = DATA_SET
    args.input_size = INPUT_SIZE
    args.imagenet_default_mean_and_std = True

    print("\n加载数据集...")
    train_dataset, num_classes = build_dataset(is_train="train", args=args)
    val_dataset, _             = build_dataset(is_train="val",   args=args)
    test_dataset, _            = build_dataset(is_train=False,   args=args)

    train_loader = DataLoader(train_dataset, BATCH_SIZE, shuffle=True,  num_workers=NUM_WERS, pin_memory=True)
    val_loader   = DataLoader(val_dataset,   BATCH_SIZE, shuffle=False, num_workers=NUM_WERS, pin_memory=True)
    test_loader  = DataLoader(test_dataset,  BATCH_SIZE, shuffle=False, num_workers=NUM_WERS, pin_memory=True)

    print(f"\n训练集: {len(train_dataset)}")
    print(f"验证集: {len(val_dataset)}")
    print(f"测试集: {len(test_dataset)}")
    print(f"类别数: {num_classes}")

    model = create_model_with_pretrained(
        num_classes=num_classes,
        pretrained_path=PRETRAINED_PATH,
        freeze_layers=FREEZE_LAYERS,
        freeze_ratio=FREEZE_RATIO,
    ).to(DEVICE)

    # ✅ 修复1：传入 ttype，分组学习率真正生效
    optimizer = torch.optim.AdamW(
        get_param_groups(model, attn_type=ttype),
        weight_decay=WEIGHT_DECAY
    )

    from torch.optim.lr_scheduler import CosineAnnealingLR, LinearLR, SequentialLR
    warmup = LinearLR(optimizer, start_factor=0.01, end_factor=1.0, total_iters=10)
    cosine = CosineAnnealingLR(optimizer, T_max=EPOCHS - 10, eta_min=5e-6)
    scheduler = SequentialLR(optimizer, schedulers=[warmup, cosine], milestones=[10])

    #修改
    # scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
    #     optimizer, T_max=EPOCHS, eta_min=5e-6
    # )

    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)

    best_val = 0
    best_model_path = os.path.join(OUTPUT_DIR, "best_model.pth")
    start_time = time.time()

    for epoch in range(EPOCHS):
        train_loss, train_acc = train_one_epoch(model, train_loader, criterion, optimizer, DEVICE)
        val_loss,   val_acc   = test(model, val_loader,  criterion, DEVICE)
        test_loss,  test_acc  = test(model, test_loader, criterion, DEVICE)
        scheduler.step()
        current_lr = optimizer.param_groups[0]['lr']

        msg = (f"Epoch {epoch+1:3d}/{EPOCHS} | "
               f"Train Acc: {train_acc:.2f}% | Val Acc: {val_acc:.2f}% | Test Acc: {test_acc:.2f}% | "
               f"Train Loss: {train_loss:.3f} | Val Loss: {val_loss:.3f} | Test Loss: {test_loss:.3f} | "
               f"LR: {current_lr:.6f}")
        print(msg)
        log_file.write(msg + "\n")
        log_file.flush()

        writer.add_scalar("Acc/Train", train_acc, epoch)
        writer.add_scalar("Acc/Val",   val_acc,   epoch)
        writer.add_scalar("Acc/Test",  test_acc,  epoch)
        writer.add_scalar("Loss/Train", train_loss, epoch)
        writer.add_scalar("Loss/Val",   val_loss,   epoch)
        writer.add_scalar("Loss/Test",  test_loss,  epoch)
        writer.add_scalar("LR", current_lr, epoch)

        if val_acc > best_val:
            best_val = val_acc
            torch.save({
                'model_state_dict': model.state_dict(),
                'val_acc': best_val,
                'epoch': epoch + 1,
            }, best_model_path)
            best_msg = f"  → 新最佳模型！验证: {best_val:.2f}%  (Epoch {epoch+1})"
            print(best_msg)
            log_file.write(best_msg + "\n")
            log_file.flush()

    # ✅ 修复2：训练结束后加载 best_model 重新跑测试集，结果才准确
    print("\n加载最佳模型，评估测试集...")
    best_ckpt = torch.load(best_model_path, map_location=DEVICE)
    model.load_state_dict(best_ckpt['model_state_dict'])
    _, best_test_acc = test(model, test_loader, criterion, DEVICE)

    print("\n" + "=" * 60)
    print("训练完成！")
    print("=" * 60)
    final_msg = (f"\n总耗时: {(time.time() - start_time) / 60:.2f} 分钟\n"
                 f"注意力类型: {ttype.upper()}\n"
                 f"最佳验证准确率 (Epoch {best_ckpt['epoch']}): {best_val:.2f}%\n"
                 f"最佳模型测试准确率: {best_test_acc:.2f}%\n")   # ← 这才是正确的对比数字
    print(final_msg)
    log_file.write(final_msg)
    log_file.close()
    writer.close()


if __name__ == "__main__":
    main()
