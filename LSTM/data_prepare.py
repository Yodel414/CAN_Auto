import numpy as np
import random
import h5py
import matplotlib.pyplot as plt
from pathlib import Path
ts = 0.01
duration = 3
batch_size = (int)(duration / ts)
sample_rate = int(round(1.0 / ts))
total_data_set_size = 10000
# def generate_constant_signal(amplitude=1.0):
#     t = np.linspace(0, duration, batch_size, endpoint=False)
#     y = np.full_like(t, amplitude)
#     return y

def generate_trash_signal(amplitude=1.0, frequency=1.0, start_point=0,trash_type = 1):
    t = np.linspace(0, duration, batch_size, endpoint=False)
    y = np.full_like(t, 0)
    trash_segment_length = batch_size - start_point
            #     y[index] = y[index - 1] + rise_ratio
            # if y[index] >= amplitude:
            # y[index] = amplitude
    if trash_type:
        trash_segment = amplitude * np.sin(2 * np.pi * frequency * t)
    else:
        trash_segment = np.full_like(t, 0)
        rise_ratio = random.uniform(0.3, 0.5)
        amplitude=random.uniform(1, 40)
        for idx in range(1,trash_segment_length):
            trash_segment[idx] = trash_segment[idx - 1] +  rise_ratio
            if trash_segment[idx] >= amplitude:
                trash_segment[idx] = amplitude

    y[start_point:batch_size] = trash_segment[0:trash_segment_length]

    return y

def generate_sine_wave(amplitude=1.0, frequency=1.0, start_point=0,cutoff = False,frame_lost = 2,part2 = 0):
    t = np.linspace(0, duration, batch_size, endpoint=False)
    y = np.zeros_like(t)

    frequency = max(frequency, 1e-6)
    cycle_duration = 1.0 / frequency
    cycle_samples = max(1, int(round(cycle_duration / ts)))

    start_index = int(max(0, min(start_point, batch_size - 1)))
    end_index = min(batch_size, start_index + cycle_samples)

    if end_index <= start_index:
        return y

    local_t = np.linspace(
        0,
        (end_index - start_index) * ts,
        end_index - start_index,
        endpoint=False,
    )
    sine_segment = amplitude * np.sin(2 * np.pi * frequency * local_t)
    if len(sine_segment) > 1:
        for idx in range(1,len(sine_segment)):
            if idx % frame_lost != 0:
                sine_segment[idx] = sine_segment[idx - 1]
        if part2 != 0:
            y[start_index:end_index] = sine_segment
            if cutoff:
                cutoff_start= end_index - 1
                cutoff_end = min(end_index + 20,batch_size)
                y[cutoff_start:cutoff_end] = y[cutoff_start]
        else:
            part2_length = max(30,random.randint(0, len(local_t)))
            # part2_length = min((int) (random.uniform(0.5, 2.5) / ts),len(sine_segment))
            y[0:part2_length] = sine_segment[-part2_length:]
            if cutoff:
                end_index = len(sine_segment)
                cutoff_start= end_index - 1
                cutoff_end = min(end_index + 20,batch_size)
                y[cutoff_start:cutoff_end] = y[cutoff_start]

    return y
def generate_trapezoid(
    start_point = 0,
	amplitude=1.0,
	rise_ratio=0.25,
    fall_ratio=-0.25,
	flat_length=0.5,
    again = False,
    rest_length=0.2):

    t = np.linspace(0.0, duration, batch_size, endpoint=False)
    y = np.full_like(t, 0)
    top_counter = 0
    bottom_counter = 0
    again_counter = 0
    to_the_top = False
    begin_to_descend = False
    begin_to_ascend = True
    to_the_bottom = False
    finish = False
    if random.randint(0,4) == 0:
        bottom_amplitude = -amplitude - random.uniform(0, 0.5)* amplitude
    else:
        bottom_amplitude = -amplitude
    # end_index = batch_size
    for index in range(batch_size):
        if index < start_point:
            y[index] = 0
            continue
        elif not to_the_top and begin_to_ascend and not finish:
            y[index] = y[index - 1] + rise_ratio
            if y[index] >= amplitude:
                y[index] = amplitude
                to_the_top = True
                begin_to_ascend = False
            continue
        elif to_the_top:
            y[index] = amplitude
            top_counter = top_counter + 1
            if top_counter >= (int)(flat_length / ts):
                to_the_top = False
                begin_to_ascend = False
                begin_to_descend = True
                top_counter = 0
            continue
        elif begin_to_descend:
            y[index] = y[index - 1] + fall_ratio
            if y[index] <= bottom_amplitude:
                y[index] = bottom_amplitude
                to_the_bottom = True
                begin_to_descend = False
            continue
        elif to_the_bottom:
            y[index] = y[index - 1]
            bottom_counter = bottom_counter + 1
            if bottom_counter >= (int)(flat_length / ts):
                begin_to_descend = False
                to_the_bottom = False
                begin_to_ascend = True
                bottom_counter = 0
                finish = True
        elif begin_to_ascend and finish:
            y[index] = y[index - 1] + rise_ratio
            if y[index] >= 0:
                y[index] = 0
                # end_index = min(index,end_index)
                if again == 0:
                    again_counter = again_counter + 1
                    if again_counter >= (int)(rest_length / ts):
                        finish = False
                        again_counter = 0
                
    return y

def build_signal_dataset(iterations=total_data_set_size):
    total_signals = iterations * 3
    dataset = np.zeros((total_signals, batch_size, 2), dtype=np.float32)
    labels = np.zeros(total_signals, dtype=np.int8)
    signal_index = 0

    for _ in range(iterations):
        # 生成正弦波
        sin_amplitude = random.uniform(1, 40)
        sin_frequency = random.uniform(0.5, 1.0)
        sin_cycle_samples = max(1, int(round((1.0 / sin_frequency) / ts)))
        max_start = max(10, batch_size - sin_cycle_samples)
        
        if max_start != 0:
            cutoff = (bool)(random.randint(0, 1))
            sin_start = random.randint(10, max_start)
        else:
            cutoff = False
            sin_start = random.randint(0, max_start)
        y_sin = generate_sine_wave(
            amplitude=sin_amplitude,
            frequency=sin_frequency,
            start_point=sin_start,
            cutoff=cutoff,
            frame_lost=random.randint(1, 4),
            part2 = (bool)(random.randint(0, 2))
        )
        dataset[signal_index, :, 0] = y_sin
        labels[signal_index] = 1
        signal_index += 1
        
        # 生成梯形波
        again_flag = (bool)(random.randint(0, 4))
        rise_ratio = random.uniform(0.3, 0.5)
        rest_length=random.uniform(0.5, 0.8)
        y_trap = generate_trapezoid(
            start_point=random.randint(0, 60),
            amplitude=random.uniform(1, 40),
            rise_ratio=rise_ratio,
            fall_ratio=-rise_ratio,
            flat_length=random.uniform(0.3, 2.0),
            again = again_flag,
            rest_length=rest_length
        )
        dataset[signal_index, :, 0] = y_trap
        labels[signal_index] = 2
        signal_index += 1

        # y_const = generate_constant_signal(amplitude=random.uniform(0, 0.05))
        # dataset[signal_index, :, 0] = y_const
        # labels[signal_index] = 0
        # signal_index += 1
        trash_type = (bool)(random.randint(0, 1))
        sin_amplitude = random.uniform(1, 40)
        sin_frequency = random.uniform(0.4, 0.6)
        sin_start = random.randint(210, 300)
        y_trash = generate_trash_signal(sin_amplitude,sin_frequency,sin_start,trash_type)
        dataset[signal_index, :, 0] = y_trash
        labels[signal_index] = 0
        signal_index += 1

    return dataset, labels


if __name__ == "__main__":
    dataset, labels = build_signal_dataset()

    # 将输出路径设置为当前脚本同级目录下的 H5/train_data.h5
    output_dir = Path(__file__).resolve().parent / "H5"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "train_data.h5"

    with h5py.File(output_path, 'w') as f:
        data_dset = f.create_dataset(
            'ts_data', 
            data=dataset,
            compression='gzip',  # 压缩节省空间
            compression_opts=3
        )
        # 存储标签
        label_dset = f.create_dataset(
            'labels',
            data=labels,
            compression='gzip',
            compression_opts=1  # 标签数据小，压缩级别可低
        )
        
        # 添加元数据（关键：标注标签含义和数据维度）
        data_dset.attrs['dimensions'] = '(样本数, 时间步, 特征维度[t,y])'
        data_dset.attrs['time_steps'] = 300
        data_dset.attrs['feature_num'] = 1
        label_dset.attrs['label_num'] = 3

