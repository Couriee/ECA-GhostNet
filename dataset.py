import os
import torch
from torch.utils.data import random_split, Subset
from torchvision import datasets, transforms
from timm.data import create_transform
from timm.data.constants import (
    IMAGENET_DEFAULT_MEAN, IMAGENET_DEFAULT_STD,
    IMAGENET_INCEPTION_MEAN, IMAGENET_INCEPTION_STD
)

torch.manual_seed(42)
torch.cuda.manual_seed(42)

class ImageFolderLMDB(torch.utils.data.Dataset):
    def __init__(self, db_path, transform=None):
        import lmdb, pickle, six
        self.db_path = db_path
        self.env = lmdb.open(db_path, subdir=False, readonly=True, lock=False, readahead=False, meminit=False)
        with self.env.begin(write=False) as txn:
            self.length = pickle.loads(txn.get(b'__len__'))
            self.keys = pickle.loads(txn.get(b'__keys__'))
        self.transform = transform

    def __getitem__(self, idx):
        import pickle, six
        env = self.env
        with env.begin(write=False) as txn:
            byteflow = txn.get(self.keys[idx])
        unpacked = pickle.loads(byteflow)
        from PIL import Image
        buf = six.BytesIO(unpacked[0])
        img = Image.open(buf).convert('RGB')
        label = unpacked[1]
        if self.transform is not None:
            img = self.transform(img)
        return img, label

    def __len__(self):
        return self.length


def stratified_split(dataset, train_ratio=0.8, val_ratio=0.1, seed=42):
    class_to_indices = {}
    for idx, (_, label) in enumerate(dataset.samples):
        class_to_indices.setdefault(label, []).append(idx)

    generator = torch.Generator().manual_seed(seed)
    train_indices, val_indices, test_indices = [], [], []

    for label in sorted(class_to_indices):
        indices = class_to_indices[label]
        perm = torch.randperm(len(indices), generator=generator).tolist()
        indices = [indices[i] for i in perm]

        train_len = int(train_ratio * len(indices))
        val_len = int(val_ratio * len(indices))

        train_indices.extend(indices[:train_len])
        val_indices.extend(indices[train_len:train_len + val_len])
        test_indices.extend(indices[train_len + val_len:])

    train_indices = [train_indices[i] for i in torch.randperm(len(train_indices), generator=generator).tolist()]
    val_indices = [val_indices[i] for i in torch.randperm(len(val_indices), generator=generator).tolist()]
    test_indices = [test_indices[i] for i in torch.randperm(len(test_indices), generator=generator).tolist()]

    return Subset(dataset, train_indices), Subset(dataset, val_indices), Subset(dataset, test_indices)


def build_transform(is_train, args):
    resize_im = args.input_size > 32
    imagenet_default_mean_and_std = getattr(args, 'imagenet_default_mean_and_std', True)
    mean = IMAGENET_DEFAULT_MEAN if imagenet_default_mean_and_std else IMAGENET_INCEPTION_MEAN
    std = IMAGENET_DEFAULT_STD if imagenet_default_mean_and_std else IMAGENET_INCEPTION_STD

    if is_train:
        transform = create_transform(
            input_size=args.input_size,
            is_training=True,
            color_jitter=0.1,
            auto_augment='',
            interpolation='bicubic',
            re_prob=0.1,
            mean=mean,
            std=std,
        )
        if not resize_im:
            transform.transforms[0] = transforms.RandomCrop(args.input_size, padding=4)
        return transform

    t = []
    if resize_im:
        if args.input_size >= 384:
            t.append(transforms.Resize((args.input_size, args.input_size), interpolation=transforms.InterpolationMode.BICUBIC))
        else:
            size = int(args.input_size / (224/256))
            t.append(transforms.Resize(size, interpolation=transforms.InterpolationMode.BICUBIC))
            t.append(transforms.CenterCrop(args.input_size))
    t.append(transforms.ToTensor())
    t.append(transforms.Normalize(mean, std))
    return transforms.Compose(t)


def build_dataset(is_train, args):
    # 训练用训练变换，验证/测试用测试变换
    if is_train == "train":
        transform = build_transform(True, args)
    else:
        transform = build_transform(False, args)

    if args.data_set == "FIRE_SMOKE":
        root = args.data_path
        nb_classes = 3

        if is_train == "train":
            dataset = datasets.ImageFolder(os.path.join(root, "Train"), transform=transform)
            train_len = int(0.8 * len(dataset))
            val_len = len(dataset) - train_len
            dataset, _ = random_split(dataset, [train_len, val_len], generator=torch.Generator().manual_seed(42))
            print(f"✅ 训练集: {len(dataset)}")
        elif is_train == "val":
            dataset = datasets.ImageFolder(os.path.join(root, "Train"), transform=transform)
            train_len = int(0.8 * len(dataset))
            val_len = len(dataset) - train_len
            _, dataset = random_split(dataset, [train_len, val_len], generator=torch.Generator().manual_seed(42))
            print(f"✅ 验证集: {len(dataset)}")
        else:
            dataset = datasets.ImageFolder(os.path.join(root, "Test"), transform=transform)
            print(f"✅ 测试集: {len(dataset)}")
        print(f"📊 类别: ['Fire', 'Neutral', 'Smoke']")
        return dataset, nb_classes

    elif args.data_set == "FIRE_SMOKE_V2":
        root = args.data_path
        nb_classes = 4
        full_dataset = datasets.ImageFolder(root, transform=transform)
        train_ds, val_ds, test_ds = stratified_split(
            full_dataset,
            train_ratio=0.8,
            val_ratio=0.1,
            seed=42
        )
        if is_train == "train":
            dataset = train_ds
            print(f"✅ 训练集: {len(dataset)}")
        elif is_train == "val":
            dataset = val_ds
            print(f"✅ 验证集: {len(dataset)}")
        else:
            dataset = test_ds
            print(f"✅ 测试集: {len(dataset)}")
        print(f"📊 类别: {full_dataset.classes}")
        return dataset, nb_classes

    elif args.data_set == "FIRE_SMOKE_PRESPLIT":
        # 直接读取已经物理划分好的文件夹（train/val/test）
        root = args.data_path
        # 自动检测类别数（以 train 子目录为准）
        temp_ds = datasets.ImageFolder(os.path.join(root, "train"), transform=None)
        nb_classes = len(temp_ds.classes)
        if is_train == "train":
            dataset = datasets.ImageFolder(os.path.join(root, "train"), transform=transform)
            print(f"✅ 训练集: {len(dataset)}")
        elif is_train == "val":
            dataset = datasets.ImageFolder(os.path.join(root, "val"), transform=transform)
            print(f"✅ 验证集: {len(dataset)}")
        else:
            dataset = datasets.ImageFolder(os.path.join(root, "test"), transform=transform)
            print(f"✅ 测试集: {len(dataset)}")
        print(f"📊 类别: {temp_ds.classes}")
        return dataset, nb_classes

    elif args.data_set == "NEU_DET":
        root = args.data_path
        nb_classes = 6
        full = datasets.ImageFolder(root, transform=transform)
        train_len = int(0.8 * len(full))
        val_len = len(full) - train_len
        train_ds, val_ds = random_split(full, [train_len, val_len], generator=torch.Generator().manual_seed(42))
        if is_train == "train":
            dataset = train_ds
            print(f"✅ NEU训练集: {len(dataset)}")
        else:
            dataset = val_ds
            print(f"✅ NEU验证集: {len(dataset)}")
        print(f"📊 类别: {full.classes}")
        return dataset, nb_classes

    else:
        raise NotImplementedError(f"未知的数据集选项: {args.data_set}")