import numpy as np
import matplotlib.pyplot as plt
plt.rcParams["font.sans-serif"] = ["SimHei"]
plt.rcParams["axes.unicode_minus"] = False

x = np.linspace(-5,5,500)

# Sigmoid
plt.subplot(1,3,1)
plt.plot(x,1/(1+np.exp(-x)),c='r')
plt.title('Sigmoid')
plt.grid(True)

# Tanh
plt.subplot(1,3,2)
plt.plot(x,np.tanh(x),c='g')
plt.title('Tanh')
plt.grid(True)

# ReLU
plt.subplot(1,3,3)
plt.plot(x,np.maximum(0,x),c='b')
plt.title('ReLU')
plt.grid(True)

plt.tight_layout()
plt.show()
