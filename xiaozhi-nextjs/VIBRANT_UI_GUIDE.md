# 🎨 Vibrant Glassmorphism UI - Quick Reference

## 🚀 Những gì đã thêm mới

### **1. Animated Gradient Background**
Body giờ có 5 radial gradients với animation 15s:
- Indigo (25% opacity)
- Purple (25% opacity)  
- Cyan (25% opacity)
- Pink (20% opacity)
- Emerald (15% opacity)

### **2. Enhanced Glass Components**

#### **Stat Cards với Gradients**
```tsx
<div className="stat-card-gradient floating-slow">
  <div className="icon-bg-primary rounded-xl p-3">
    <Icon />
  </div>
  <h3 className="gradient-text">1247</h3>
  <p>Truy vấn</p>
</div>
```

#### **Vibrant Glass Cards**
```tsx
<div className="glass-card-vibrant floating-medium">
  <h3>Card Title</h3>
  <p>Content here...</p>
</div>
```

#### **Colorful Icon Backgrounds**
```tsx
<div className="icon-bg-primary">📊</div>   <!-- Indigo → Purple -->
<div className="icon-bg-secondary">👥</div> <!-- Purple → Pink -->
<div className="icon-bg-accent">⚡</div>    <!-- Cyan → Emerald -->
<div className="icon-bg-success">✅</div>   <!-- Emerald → Light Green -->
```

### **3. Animated Text Effects**

#### **Gradient Text**
```tsx
<h1 className="gradient-text">Xiaozhi Core</h1>
```
Tự động chạy gradient animation 8s với 4 màu.

#### **Glow Effects**
```tsx
<div className="glow-primary">Primary Glow</div>
<div className="glow-success">Success Glow</div>
<div className="glow-accent">Accent Glow</div>
```

### **4. Floating Animations**

```tsx
<div className="floating-slow">Slow Float (4s)</div>
<div className="floating-medium">Medium Float (3s)</div>
<div className="floating-fast">Fast Float (2s)</div>
```

### **5. Vibrant Buttons**

```tsx
<button className="btn-vibrant-primary">
  Click Me
</button>
```
Gradient animation với glow effect khi hover.

### **6. Colorful Badges**

```tsx
<span className="badge-vibrant primary">
  <span className="status-online"></span>
  Online
</span>

<span className="badge-vibrant success">
  ✅ Success
</span>

<span className="badge-vibrant warning">
  ⚠️ Warning
</span>
```

### **7. Enhanced Progress Bars**

```tsx
<div className="progress-vibrant">
  <div className="progress-vibrant-fill" style="width: 75%"></div>
</div>
```
Gradient flow animation tự động.

### **8. Status Indicators với Pulse**

```tsx
<span className="status-online">●</span>  <!-- Pulse glow animation -->
<span className="status-offline">●</span>
```

### **9. Sparkle Effect**

```tsx
<div className="sparkle">
  Premium Feature ✨
</div>
```

## 📊 Example: Dashboard Stat Card

```tsx
<div className="stat-card-gradient floating-slow">
  <div className="flex items-center justify-between mb-4">
    <div className="icon-bg-primary rounded-xl p-3">
      <span className="material-symbols-outlined text-white text-2xl">
        analytics
      </span>
    </div>
    <span className="badge-vibrant success">
      <span className="status-online"></span>
      Live
    </span>
  </div>
  
  <h3 className="gradient-text text-4xl font-bold mb-2">
    1,247
  </h3>
  
  <p className="text-slate-400 text-sm mb-3">
    Truy vấn hôm nay
  </p>
  
  <div className="progress-vibrant">
    <div className="progress-vibrant-fill" style="width: 85%"></div>
  </div>
</div>
```

## 🎯 Example: Feature Card

```tsx
<div className="glass-card-vibrant floating-medium">
  <div className="flex items-center gap-3 mb-4">
    <div className="icon-bg-accent rounded-lg p-2">
      <span className="material-symbols-outlined text-white">
        bolt
      </span>
    </div>
    <h3 className="text-xl font-semibold">
      Hành động nhanh
    </h3>
  </div>
  
  <div className="space-y-2">
    <button className="btn-vibrant-primary w-full">
      Tải tài liệu lên
    </button>
    <button className="btn-secondary w-full">
      Đồng bộ vector index
    </button>
  </div>
</div>
```

## 🌈 Color Combinations

### **Icon Backgrounds**
- `icon-bg-primary`: Indigo → Purple (Analytics, Stats)
- `icon-bg-secondary`: Purple → Pink (Users, Social)
- `icon-bg-accent`: Cyan → Emerald (Speed, Performance)
- `icon-bg-success`: Emerald → Light Green (Success, Complete)

### **Glow Effects**
- `glow-primary`: Indigo glow (Primary actions)
- `glow-success`: Emerald glow (Success states)
- `glow-accent`: Cyan glow (Highlights)

### **Pulse Animations**
- `pulse-glow`: Indigo pulse (Attention)
- `status-online`: Emerald pulse (Online status)

## 🎨 Animation Speeds

| Class | Duration | Use Case |
|-------|----------|----------|
| `floating-slow` | 4s | Large cards, hero sections |
| `floating-medium` | 3s | Medium cards, features |
| `floating-fast` | 2s | Small elements, icons |
| `pulse-glow` | 2s | Status indicators |
| `gradientShift` | 15s | Background |
| `gradientFlow` | 8s | Text gradients |
| `shimmer` | 3s | Card highlights |

## 💡 Best Practices

1. **Không overuse animations** - Chỉ dùng cho elements quan trọng
2. **Combine effects** - Mix floating + glow cho premium feel
3. **Consistent timing** - Dùng cùng animation speed cho cùng loại elements
4. **Accessibility** - Respect `prefers-reduced-motion`
5. **Performance** - Limit số lượng animated elements trên 1 page

## 🚀 Quick Start

### **Dashboard Page**
```tsx
// Stats row
<div className="grid grid-cols-4 gap-6 mb-8">
  <div className="stat-card-gradient floating-slow">...</div>
  <div className="stat-card-gradient floating-medium">...</div>
  <div className="stat-card-gradient floating-slow">...</div>
  <div className="stat-card-gradient floating-medium">...</div>
</div>

// Feature cards
<div className="grid grid-cols-2 gap-6">
  <div className="glass-card-vibrant floating-medium">...</div>
  <div className="glass-card-vibrant floating-slow">...</div>
</div>
```

### **Hero Section**
```tsx
<div className="glass-panel-lg floating-slow">
  <h1 className="gradient-text text-6xl font-black mb-4">
    Xiaozhi Core
  </h1>
  <p className="text-slate-300 text-xl mb-6">
    Trí tuệ RAG v4.2
  </p>
  <button className="btn-vibrant-primary pulse-glow">
    Bắt đầu ngay
  </button>
</div>
```

---

**Refresh browser tại http://localhost:3001 để xem tất cả effects mới!** 🎉
