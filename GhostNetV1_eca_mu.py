import torch
import math
import torch.nn as nn
from torch.nn import init

def _make_divisible(v, divisor=4, min_value=None):
    if min_value is None:
        min_value = divisor
    new_v = max(min_value, int(v + divisor / 2) // divisor * divisor)
    if new_v < 0.9 * v:
        new_v += divisor
    return new_v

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
        init_channels = math.ceil(oup / ratio)
        new_channels = init_channels * (ratio - 1)

        self.primary_conv = nn.Sequential(
            nn.Conv2d(inp, init_channels, kernel_size, stride, kernel_size//2, bias=False),
            nn.BatchNorm2d(init_channels),
            nn.ReLU(inplace=True) if relu else nn.Identity(),
        )

        self.cheap_operation = nn.Sequential(
            nn.Conv2d(init_channels, new_channels, dw_size, 1, dw_size//2,
                      groups=init_channels, bias=False),
            nn.BatchNorm2d(new_channels),
            nn.ReLU(inplace=True) if relu else nn.Identity(),
        )

    def forward(self, x):
        x1 = self.primary_conv(x)
        x2 = self.cheap_operation(x1)
        return torch.cat([x1, x2], dim=1)[:, :self.oup, :, :]

class ConvBnAct(nn.Module):
    def __init__(self, in_chs, out_chs, kernel_size=1, stride=1, act=nn.ReLU):
        super().__init__()
        self.conv = nn.Conv2d(in_chs, out_chs, kernel_size, stride,
                              kernel_size // 2, bias=False)
        self.bn = nn.BatchNorm2d(out_chs)
        self.act = act(inplace=True)

    def forward(self, x):
        return self.act(self.bn(self.conv(x)))

# -------------------- Ghost Bottleneck + ECA --------------------
class GhostBottleneck(nn.Module):
    def __init__(self, kernel_size, in_size, expand_size, out_size, act, stride,
                 use_eca=False):
        super(GhostBottleneck, self).__init__()
        self.stride = stride

        self.ghost1 = GhostModule(in_size, expand_size, relu=True)

        if stride > 1:
            self.conv_dw = nn.Conv2d(expand_size, expand_size, kernel_size, stride=stride,
                                     padding=kernel_size//2, groups=expand_size, bias=False)
            self.bn_dw = nn.BatchNorm2d(expand_size)
        else:
            self.conv_dw = None
            self.bn_dw = None

        self.eca = ECAModule(expand_size, use_max=True, use_spatial=False) if use_eca else nn.Identity()
        self.ghost2 = GhostModule(expand_size, out_size, relu=False)

        if stride == 1 and in_size == out_size:
            self.shortcut = nn.Identity()
        else:
            self.shortcut = nn.Sequential(
                nn.Conv2d(in_size, in_size, kernel_size, stride=stride,
                          padding=kernel_size//2, groups=in_size, bias=False),
                nn.BatchNorm2d(in_size),
                nn.Conv2d(in_size, out_size, 1, bias=False),
                nn.BatchNorm2d(out_size)
            )

    def forward(self, x):
        residual = x
        out = self.ghost1(x)
        if self.conv_dw is not None:
            out = self.bn_dw(self.conv_dw(out))
        out = self.eca(out)
        out = self.ghost2(out)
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
    def __init__(self, num_classes=4, act=nn.ReLU, width=1.0, dropout=0.2):
        super().__init__()
        cfgs = [
            [3, 16, 16, 0, 1],
            [3, 48, 24, 0, 2],
            [3, 72, 24, 0, 1],
            [5, 72, 40, 1, 2],
            [5, 120, 40, 1, 1],
            [3, 240, 80, 0, 2],
            [3, 200, 80, 0, 1],
            [3, 184, 80, 0, 1],
            [3, 184, 80, 0, 1],
            [3, 480, 112, 1, 1],
            [3, 672, 112, 1, 1],
            [5, 672, 160, 1, 2],
            [5, 960, 160, 0, 1],
            [5, 960, 160, 1, 1],
            [5, 960, 160, 0, 1],
            [5, 960, 160, 1, 1],
        ]

        input_channel = _make_divisible(16 * width, 4)
        self.conv1 = nn.Conv2d(3, input_channel, 3, stride=2, padding=1, bias=False)
        self.bn1 = nn.BatchNorm2d(input_channel)
        self.act1 = act(inplace=True)

        layers = []
        for k, exp_size, c, use_eca, s in cfgs:
            output_channel = _make_divisible(c * width, 4)
            hidden_channel = _make_divisible(exp_size * width, 4)
            layers.append(GhostBottleneck(k, input_channel, hidden_channel,
                                          output_channel, act, s,
                                          use_eca=bool(use_eca)))
            input_channel = output_channel
        output_channel = _make_divisible(960 * width, 4)
        layers.append(ConvBnAct(input_channel, output_channel, 1, act=act))
        self.stages = nn.Sequential(*layers)

        self.gap = MultiScaleGAP(output_channel)
        self.linear3 = nn.Linear(output_channel, 1280, bias=True)
        self.act2 = act(inplace=True)
        self.drop = nn.Dropout(dropout)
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
        out = self.gap(out)
        out = self.drop(self.act2(self.linear3(out)))
        return self.linear4(out)
