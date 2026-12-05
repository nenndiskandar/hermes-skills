# B-Pro 5 APK Variants & Preferred Workflow

## APK Size & Development History

### Current Version (New API)
- **Package:** `com.dawnwin.brica`
- **Size:** ~67.5 MB
- **Release:** Sep 30, 2020
- **Description:** Main Brica BPRO5 app with improved functionality
- **Installation:** Available on Google Store

### Legacy Version (Recommended for Protocol Work)
- **Package:** `com.brica`
- **Size:** ~28.6 MB (1/3 of current)
- **Release:** May 13, 2016
- **Description:** Original Brica BPRO5 AP app with basic connectivity features
- **Download:** [APKPure](https://apkpure.com/brica-bpro5-ap/com.brica)

## Recommended Approach

### For Direct Camera Connection (WiFi AP Mode)
1. **Use legacy APK (28.6 MB)** - Smaller, lighter, more stable
2. **Install on Android device** (phone or tablet)
3. **Connect to BPRO5 AE 2S WiFi** (password: `1234567890`)
4. **Open app** - Automatically authenticates with camera

**Why legacy APK works better:**
- Smaller download, faster install
- Simpler UI focuses on camera connectivity
- More stable protocol implementation
- Fewer background services

### For Router Configuration (WiFi STA Bridge)
1. **Set static route** on router:
   ```bash
   ip route add 192.168.100.0/24 dev phy0-sta0 metric 50
   ```
2. **Reconfigure camera** to use router subnet (192.168.42.x) via app or web UI
3. **Verify connection:** `ping -c 2 192.168.42.1`

### When to Use Which Approach

#### **Use Legacy APK if:**
- You need quick setup
- You want minimal app complexity
- You need the protocol for debugging/integration
- Phone connectivity works, you just need the camera stream

#### **Use Current APK if:**
- You need advanced features
- You want automatic updates
- You need more UI functionality (editing settings, etc.)

#### **Use Router WiFi Bridge if:**
- You need web access to camera
- You want to integrate camera into existing network
- You need protocol debugging from router

## APK Installation Instructions

### Legacy APK (Recommended for Protocol Work)
```bash
# Download from APKPure
# Install: Enable 'Unknown Sources' if needed
# Open and connect to BPRO5 AE 2S WiFi
# App authenticates automatically
```

### Current APK
```bash
# Download from Google Store or APKPure
# Standard Android installation
```

## Key Differences in APKs

### Legacy APK (`com.brica`)
- **Size:** 28.6 MB
- **Protocol:** Full IPCar implementation
- **Features:** Basic connectivity, live view, file transfer
- **Stability:** More stable, less complex

### Current APK (`com.dawnwin.brica`)
- **Size:** 67.5 MB
- **Protocol:** Enhanced IPCar with additional features
- **Features:** UI improvements, additional services, auto-updates
- **Stability:** More features, slightly more complex

## Summary

**For protocol debugging and connectivity:** Use **legacy APK (28.6 MB)** from APKPure — smaller, faster, more stable.

**For production use:** Use **current APK** if you need advanced features.

**For router configuration:** Set static route and reconfigure camera subnet to match router.

The legacy APK is recommended for getting the IPCar protocol working quickly, while the current APK is better for ongoing use with full feature set.