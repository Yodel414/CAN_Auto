import h5py
import matplotlib.pyplot as plt


def signal_data_preparation(h5_path='../H5/train_data.h5'):
    """Load the saved HDF5 signals and return a dict matching simulate_signal_data."""
    with h5py.File(h5_path, 'r') as f:
        ts_data = f['ts_data'][:]
        labels = f['labels'][:]

    signal_dict = {}
    for signal_id, sample in enumerate(ts_data):
        signal_dict[signal_id] = (
            sample[:, 0].copy(),  # time steps
            int(labels[signal_id])
        )
    return signal_dict


if __name__ == "__main__":
    signal_dict = signal_data_preparation()
    for _ in signal_dict.items():
        signal_id, (y, label) = _
        # if label == 2:
        plt.figure(figsize=(10, 4))
        plt.plot(y)
        plt.title(f'Signal ID: {signal_id}, Label: {label}')
        plt.xlabel('Time')
        plt.ylabel('Signal Value')
        plt.grid()
        plt.show()
