
import sys
import os
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, os.path.join(BASE_DIR, "protobuf_3_19"))
import tensorflow as tf
print(f"Python {sys.version}")
print(f"TensorFlow Version: {tf.__version__}")
print(f"CUDA Available: {tf.test.is_built_with_cuda()}")
print(f"GPU Available: {tf.config.list_physical_devices('GPU')}")

# 检查环境变量
print(f"\nLD_LIBRARY_PATH: {os.getenv('LD_LIBRARY_PATH')}")
print(f"PATH: {os.getenv('PATH')}")

# 尝试加载库
tf.config.list_physical_devices('GPU')