import torch
import math
import torch.nn as nn
from torch.nn import init

# -------------------- 稳定增强 ECA 注意力（零初始化残差增强，避免破坏预训练特征） --------------------
class ECAModule(nn.Module):
    def __init__(self, channels, gamma=2, b=1, use_max=True, use_spatial=False):
        super().__init__()
        t = int(abs(math.log2(channels) / gamma + b / gamma))
        kernel_size = t if t % 2 == 1 else t + 1
        large_kernel_size = kernel_size + 2

        self.avg_pool = nn.AdaptiveAvgPool2d(1)
        self.use_max = use_max
        if use_max:
            self.max_pool = nn.AdaptiveMaxPool2d(1)
            self.pool_mix = nn.Parameter(torch.tensor(0.0))
        self.conv_local = nn.Conv1d(1, 1, kernel_size=kernel_size,
                                    padding=kernel_size // 2, bias=False)
        self.conv_global = nn.Conv1d(1, 1, kernel_size=large_kernel_size,
                                     padding=large_kernel_size // 2, bias=False)
        self.branch_weights = nn.Parameter(torch.ones(2))
        self.channel_scale = nn.Parameter(torch.zeros(1))
        self.use_spatial = use_spatial
        if use_spatial:
            self.spatial = nn.Conv2d(2, 1, kernel_size=7, padding=3, bias=False)
            self.spatial_scale = nn.Parameter(torch.zeros(1))
        self.act = nn.Sigmoid()

    def forward(self, x):
        y = self.avg_pool(x).squeeze(-1).transpose(-1, -2)
        if self.use_max:
            max_y = self.max_pool(x).squeeze(-1).transpose(-1, -2)
            mix = self.pool_mix.sigmoid()
            y = mix * y + (1.0 - mix) * max_y

        branch_w = self.branch_weights.softmax(0)
        y = branch_w[0] * self.conv_local(y) + branch_w[1] * self.conv_global(y)
        channel_gate = self.act(y).transpose(-1, -2).unsqueeze(-1)
        out = x * (1.0 + self.channel_scale * (channel_gate - 0.5) * 2.0)

        if self.use_spatial:
            spatial_avg = out.mean(dim=1, keepdim=True)
            spatial_max = out.amax(dim=1, keepdim=True)
            spatial_gate = self.act(self.spatial(torch.cat([spatial_avg, spatial_max], dim=1)))
            out = out * (1.0 + self.spatial_scale * (spatial_gate - 0.5) * 2.0)

        return out

# -------------------- Ghost Module --------------------
class GhostModule(nn.Module):
    def __init__(self, inp, oup, kernel_size=1, ratio=2, dw_size=3, stride=1, relu=True):
        super(GhostModule, self).__init__()
        self.oup = oup
        init_channels = min(max(oup // ratio, 8), oup)
        new_channels  = oup - init_channels
        self.use_cheap = new_channels > 0

        self.primary_conv = nn.Sequential(
            nn.Conv2d(inp, init_channels, kernel_size, stride, kernel_size//2, bias=False),
            nn.BatchNorm2d(init_channels),
            nn.ReLU(inplace=True) if relu else nn.Identity(),
        )

        if self.use_cheap:
            larger = dw_size + 2
            # 两路各输出完整 new_channels，均值融合，无通道整除约束
            self.cheap_op1 = nn.Sequential(
                nn.Conv2d(init_channels, new_channels, dw_size, 1, dw_size//2,
                          groups=init_channels, bias=False),
                nn.BatchNorm2d(new_channels),
                nn.ReLU(inplace=True) if relu else nn.Identity(),
            )
            self.cheap_op2 = nn.Sequential(
                nn.Conv2d(init_channels, new_channels, larger, 1, larger//2,
                          groups=init_channels, bias=False),
                nn.BatchNorm2d(new_channels),
                nn.ReLU(inplace=True) if relu else nn.Identity(),
            )

    def forward(self, x):
        x1 = self.primary_conv(x)
        if not self.use_cheap:
            return x1[:, :self.oup, :, :]
        x2 = (self.cheap_op1(x1) + self.cheap_op2(x1)) * 0.5
        return torch.cat([x1, x2], dim=1)[:, :self.oup, :, :]

# -------------------- Ghost Bottleneck + ECA --------------------
class GhostBottleneck(nn.Module):
    def __init__(self, kernel_size, in_size, expand_size, out_size, act, stride,
                 use_eca=True, use_spatial_eca=False):
        super(GhostBottleneck, self).__init__()
        self.stride = stride

        self.ghost1 = GhostModule(in_size, expand_size, relu=True)

        self.conv_dw = nn.Conv2d(expand_size, expand_size, kernel_size, stride=stride,
                                 padding=kernel_size//2, groups=expand_size, bias=False)
        self.bn_dw = nn.BatchNorm2d(expand_size)
        self.act_dw = act(inplace=True)

        self.ghost2 = GhostModule(expand_size, out_size, relu=False)
        # ECA 放在 ghost2 之后，与 SE_mu 保持同一比较位置；零初始化残差使初始行为等价于原 bottleneck。
        self.eca = ECAModule(out_size, use_max=True, use_spatial=use_spatial_eca) if use_eca else nn.Identity()

        self.shortcut = nn.Identity()
        if stride == 1 and in_size != out_size:
            self.shortcut = nn.Sequential(
                nn.Conv2d(in_size, out_size, 1, bias=False),
                nn.BatchNorm2d(out_size)
            )
        elif stride == 2:
            self.shortcut = nn.Sequential(
                nn.Conv2d(in_size, in_size, kernel_size, stride=2, padding=kernel_size//2, groups=in_size, bias=False),
                nn.BatchNorm2d(in_size),
                nn.Conv2d(in_size, out_size, 1, bias=False),
                nn.BatchNorm2d(out_size)
            )

    def forward(self, x):
        residual = x
        out = self.ghost1(x)
        out = self.act_dw(self.bn_dw(self.conv_dw(out)))
        out = self.ghost2(out)
        out = self.eca(out)
        residual = self.shortcut(residual)
        return out + residual

# class MultiScaleGAP(nn.Module):
#     def __init__(self, scales=(1, 2, 4)):
#         super().__init__()
#         self.scales = scales
#         self.pools = nn.ModuleList([nn.AdaptiveAvgPool2d(scale) for scale in scales])

#     @property
#     def out_multiplier(self):
#         return sum(scale * scale for scale in self.scales)

#     def forward(self, x):
#         return torch.cat([pool(x).flatten(1) for pool in self.pools], dim=1)
class MultiScaleGAP(nn.Module):
    def __init__(self, in_channels, scales=(1, 2, 4)):
        super().__init__()
        self.pools = nn.ModuleList([nn.AdaptiveAvgPool2d(s) for s in scales])
        self.weights = nn.Parameter(torch.ones(len(scales)) / len(scales))

    def forward(self, x):
        feats = [p(x).mean([-2, -1]) for p in self.pools]
        w = self.weights.softmax(0)
        return sum(w[i] * feats[i] for i in range(len(feats)))
    
# -------------------- GhostNetV1 + ECA --------------------
class GhostNetV1(nn.Module):
    def __init__(self, num_classes=4, act=nn.ReLU):
        super().__init__()
        self.conv1 = nn.Conv2d(3, 16, 3, stride=2, padding=1, bias=False)
        self.bn1 = nn.BatchNorm2d(16)
        self.act1 = act(inplace=True)

        self.stages = nn.Sequential(
            GhostBottleneck(3, 16, 16, 16, act, 2, use_eca=False),
            GhostBottleneck(3, 16, 72, 24, act, 2, use_eca=False),
            GhostBottleneck(3, 24, 88, 24, act, 1, use_eca=False),
            GhostBottleneck(5, 24, 96, 40, act, 2, use_eca=True),
            GhostBottleneck(5, 40, 240, 40, act, 1, use_eca=True),
            GhostBottleneck(5, 40, 240, 40, act, 1, use_eca=True),
            GhostBottleneck(5, 40, 120, 48, act, 1, use_eca=True),
            GhostBottleneck(5, 48, 144, 48, act, 1, use_eca=True),
            GhostBottleneck(5, 48, 288, 96, act, 2, use_eca=True, use_spatial_eca=True),
            GhostBottleneck(5, 96, 576, 96, act, 1, use_eca=True, use_spatial_eca=True),
            GhostBottleneck(5, 96, 576, 96, act, 1, use_eca=True, use_spatial_eca=True),
        )

        self.conv2 = nn.Conv2d(96, 576, 1, bias=False)
        self.bn2 = nn.BatchNorm2d(576)
        self.act2 = act(inplace=True)
        self.gap = MultiScaleGAP(576)
        self.linear3 = nn.Linear(576, 1280, bias=False)
        self.bn3 = nn.BatchNorm1d(1280)
        self.act3 = act(inplace=True)
        self.drop = nn.Dropout(0.2)
        self.linear4 = nn.Linear(1280, num_classes)
        self.init_params()

    def init_params(self):
        for m in self.modules():
            if isinstance(m, (nn.Conv2d, nn.Conv1d)):
                init.kaiming_normal_(m.weight, mode='fan_out')
                if m.bias is not None:
                    init.constant_(m.bias, 0)
            elif isinstance(m, (nn.BatchNorm2d, nn.BatchNorm1d)):
                init.constant_(m.weight, 1)
                init.constant_(m.bias, 0)
            elif isinstance(m, nn.Linear):
                init.normal_(m.weight, std=0.001)
                if m.bias is not None:
                    init.constant_(m.bias, 0)

    def forward(self, x):
        out = self.act1(self.bn1(self.conv1(x)))
        out = self.stages(out)
        out = self.act2(self.bn2(self.conv2(out)))
        out = self.gap(out)
        out = self.drop(self.act3(self.bn3(self.linear3(out))))
        return self.linear4(out)
