import json
import matplotlib.pyplot as plt

with open('JSON/Sine_wave.json') as f:
    data = json.load(f)
    target_steer = data['0']['FCM_3_StrngWhlAgReq']
    steer_list = [item['value'] for item in target_steer]

plt.plot(steer_list)
plt.show()
segments = []
for start in range(0, len(steer_list),251):
    end = start + 500
    if end > len(steer_list):
        break
    segments.append(steer_list[start:end])
for part in segments:
    plt.plot(part)
    plt.show()