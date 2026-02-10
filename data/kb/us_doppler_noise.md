---
id: KB-US-001
title: 超声多普勒噪声与血流显示异常排查
modality: US
tags: [doppler, noise, gain, prf]
---

# 超声多普勒噪声与血流显示异常

## 彩超噪声大/血流溢出（Blooming）
**常见原因**：
- 彩色增益过高
- PRF 过低导致混叠
- 壁滤波过低

**排查与建议**（仅建议）：
1) 降低 color gain，观察噪声是否下降  
2) 提高 PRF / scale，减少 aliasing  
3) 提高 wall filter，抑制低频组织运动  
4) 调整取样门大小与角度校正  
