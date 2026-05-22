import matplotlib.pyplot as plt
import numpy as np

# 5×5 输入矩阵（随机示例值）
input_matrix = np.array([
    [1, 2, 0, 1, 0],
    [0, 1, 3, 2, 1],
    [2, 0, 1, 0, 2],
    [1, 3, 2, 1, 0],
    [0, 1, 0, 2, 1]
])

# 3×3 卷积核
kernel = np.array([
    [1, 0, 0],
    [0, 1, 0],
    [0, 0, 1]
])

# 计算输出（步长=1）
output_size = 5 - 3 + 1  # = 3
output = np.zeros((output_size, output_size))
for i in range(output_size):
    for j in range(output_size):
        output[i, j] = np.sum(input_matrix[i:i+3, j:j+3] * kernel)

# 绘图
fig, axes = plt.subplots(1, 3, figsize=(10, 4))

axes[0].imshow(input_matrix, cmap='Blues')
axes[0].set_title('输入 5×5')
for i in range(5):
    for j in range(5):
        axes[0].text(j, i, input_matrix[i, j], ha='center', va='center')

axes[1].imshow(kernel, cmap='Oranges')
axes[1].set_title('卷积核 3×3')
for i in range(3):
    for j in range(3):
        axes[1].text(j, i, kernel[i, j], ha='center', va='center')

axes[2].imshow(output, cmap='Greens')
axes[2].set_title('输出 3×3')
for i in range(3):
    for j in range(3):
        axes[2].text(j, i, int(output[i, j]), ha='center', va='center')

plt.tight_layout()
plt.savefig('conv_example_5x5.png', dpi=150)
plt.show()