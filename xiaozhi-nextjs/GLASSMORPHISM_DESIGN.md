# 🎨 Glassmorphism Design System - Xiaozhi Core

## Overview

Xiaozhi Core đã được redesign với **Glassmorphism/Neumorphism** - phong cách UI hiện đại, chuyên nghiệp với glass effects, soft shadows, và depth.

## 🎯 Design Principles

### 1. **Glass Effects**
- Frosted glass backgrounds với `backdrop-blur`
- Semi-transparent surfaces với opacity layers
- Subtle borders với `border-white/10`
- Soft shadows thay vì hard edges

### 2. **Color Palette**

```css
/* Primary Colors */
--primary: #6366f1 (Indigo)
--primary-light: #818cf8
--primary-dark: #4f46e5
--secondary: #8b5cf6 (Purple)
--accent: #06b6d4 (Cyan)

/* Glass Surfaces */
--glass: rgba(255, 255, 255, 0.05)
--glass-light: rgba(255, 255, 255, 0.1)
--glass-lighter: rgba(255, 255, 255, 0.15)

/* Background */
--background: #0f172a (Slate 900)
--background-light: #1e293b (Slate 800)
--background-lighter: #334155 (Slate 700)

/* Text */
--text: #f1f5f9 (Slate 100)
--text-secondary: #cbd5e1 (Slate 300)
--text-muted: #94a3b8 (Slate 400)

/* Status */
--success: #10b981 (Emerald)
--warning: #f59e0b (Amber)
--error: #ef4444 (Red)
--info: #3b82f6 (Blue)
```

### 3. **Gradients**

```css
/* Primary Gradient */
background: linear-gradient(to right, #6366f1, #4f46e5);

/* Multi-color Gradient */
background: linear-gradient(to right, #6366f1, #8b5cf6, #06b6d4);

/* Text Gradient */
background: linear-gradient(to right, #6366f1, #8b5cf6, #06b6d4);
background-clip: text;
-webkit-background-clip: text;
color: transparent;
```

### 4. **Shadows**

```css
/* Glass Shadow */
box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);

/* Glass Large */
box-shadow: 0 15px 40px 0 rgba(0, 0, 0, 0.5);

/* Glass XL */
box-shadow: 0 20px 60px 0 rgba(0, 0, 0, 0.6);

/* Neumorphic */
box-shadow: 20px 20px 60px #0a0f1a, -20px -20px 60px #14213a;

/* Inner Glow */
box-shadow: inset 0 1px 0 0 rgba(255, 255, 255, 0.1);
```

### 5. **Border Radius**

```css
/* Default */
border-radius: 0.75rem; /* 12px */

/* Large */
border-radius: 1rem; /* 16px */

/* XL */
border-radius: 1.25rem; /* 20px */

/* 2XL */
border-radius: 1.5rem; /* 24px */

/* 3XL */
border-radius: 2rem; /* 32px */

/* Full */
border-radius: 9999px;
```

## 📦 Component Classes

### Glass Panel

```tsx
<div className="glass-panel">
  <!-- Content -->
</div>

<div className="glass-panel-lg">
  <!-- Larger glass effect -->
</div>
```

**CSS:**
```css
.glass-panel {
  @apply bg-glass backdrop-blur-glass border border-white/10 shadow-glass;
}

.glass-panel-lg {
  @apply bg-glass-light backdrop-blur-glass-lg border border-white/20 shadow-glass-lg;
}
```

### Glass Card

```tsx
<div className="glass-card">
  <h3>Card Title</h3>
  <p>Card content...</p>
</div>
```

**CSS:**
```css
.glass-card {
  @apply bg-glass backdrop-blur-glass rounded-2xl p-6 border border-white/10 shadow-glass transition-all duration-300;
}

.glass-card:hover {
  @apply bg-glass-light border-white/20 shadow-glass-lg;
}
```

### Neumorphic Card

```tsx
<div className="neuro-card">
  <h3>Neumorphic Card</h3>
</div>
```

**CSS:**
```css
.neuro-card {
  @apply bg-background-light rounded-2xl p-6 shadow-neumorphic transition-all duration-300;
}

.neuro-card:hover {
  @apply shadow-glass-xl translate-y-[-2px];
}
```

### Buttons

```tsx
<!-- Primary Button -->
<button className="btn-primary">
  Click Me
</button>

<!-- Secondary Button -->
<button className="btn-secondary">
  Cancel
</button>
```

**CSS:**
```css
.btn-primary {
  @apply bg-gradient-to-r from-primary to-primary-dark text-white font-semibold py-3 px-6 rounded-xl shadow-glass transition-all duration-300;
}

.btn-primary:hover {
  @apply shadow-glass-lg -translate-y-1 scale-105;
}

.btn-secondary {
  @apply bg-glass backdrop-blur-glass text-text font-medium py-3 px-6 rounded-xl border border-white/20 shadow-glass transition-all duration-300;
}

.btn-secondary:hover {
  @apply bg-glass-light border-white/30 shadow-glass-lg;
}
```

### Input Fields

```tsx
<input 
  type="text" 
  className="input-glass" 
  placeholder="Enter text..."
/>
```

**CSS:**
```css
.input-glass {
  @apply bg-glass backdrop-blur-glass text-text border border-white/10 rounded-xl px-4 py-3 focus:border-primary/50 focus:outline-none focus:ring-2 focus:ring-primary/20 transition-all placeholder:text-text-muted;
}
```

### Badges

```tsx
<span className="glass-badge success">
  <span className="status-dot online"></span>
  Online
</span>

<span className="glass-badge error">
  <span className="status-dot offline"></span>
  Offline
</span>
```

**CSS:**
```css
.glass-badge {
  @apply inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-semibold backdrop-blur-glass border shadow-inner-glow;
}

.glass-badge.success {
  @apply bg-success/20 text-success border-success/30;
}

.glass-badge.error {
  @apply bg-error/20 text-error border-error/30;
}
```

### Chat Bubbles

```tsx
<!-- User Message -->
<div className="chat-bubble-user">
  User message here
</div>

<!-- System Message -->
<div className="chat-bubble-system">
  System response here
</div>
```

**CSS:**
```css
.chat-bubble-user {
  @apply bg-gradient-to-br from-primary to-primary-dark text-white rounded-2xl rounded-br-md p-4 max-w-[80%] ml-auto shadow-glass;
}

.chat-bubble-system {
  @apply bg-glass backdrop-blur-glass text-text rounded-2xl rounded-bl-md p-4 max-w-[80%] border border-white/10 shadow-glass;
}
```

### Source Cards

```tsx
<div className="source-card">
  <h4>Document Title</h4>
  <p>Document content preview...</p>
  <span className="text-xs text-text-muted">source.md</span>
</div>
```

**CSS:**
```css
.source-card {
  @apply bg-glass backdrop-blur-glass rounded-xl p-5 border border-white/10 shadow-glass transition-all duration-300;
  position: relative;
  overflow: hidden;
}

.source-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 3px;
  height: 100%;
  background: linear-gradient(to bottom, #6366f1, #8b5cf6);
}

.source-card:hover {
  @apply bg-glass-light border-white/20 shadow-glass-lg -translate-y-1;
}
```

### Tables

```tsx
<table className="glass-table">
  <thead>
    <tr>
      <th>Column 1</th>
      <th>Column 2</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Data 1</td>
      <td>Data 2</td>
    </tr>
  </tbody>
</table>
```

## 🎭 Animations

### Floating Animation

```tsx
<div className="floating">
  <!-- Floating element -->
</div>
```

**CSS:**
```css
.floating {
  animation: floating 3s ease-in-out infinite;
}

@keyframes floating {
  0%, 100% { transform: translateY(0px); }
  50% { transform: translateY(-10px); }
}
```

### Slide In Up

```tsx
<div className="animate-slide-in-up">
  <!-- Animated content -->
</div>
```

## 🌈 Background Effects

### Gradient Mesh Background

```tsx
<body className="bg-background">
  <!-- Radial gradients are applied in globals.css -->
</body>
```

**CSS:**
```css
body {
  background-image: 
    radial-gradient(at 0% 0%, rgba(99, 102, 241, 0.15) 0px, transparent 50%),
    radial-gradient(at 100% 0%, rgba(139, 92, 246, 0.15) 0px, transparent 50%),
    radial-gradient(at 100% 100%, rgba(6, 182, 212, 0.15) 0px, transparent 50%),
    radial-gradient(at 0% 100%, rgba(99, 102, 241, 0.15) 0px, transparent 50%);
}
```

## 📱 Responsive Design

All components are responsive by default using Tailwind's responsive utilities:

```tsx
<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
  <!-- Responsive grid -->
</div>
```

## 🎨 Usage Examples

### Complete Card Example

```tsx
<div className="glass-card">
  <div className="flex items-center justify-between mb-4">
    <h3 className="text-lg font-semibold text-text">Card Title</h3>
    <span className="glass-badge success">
      <span className="status-dot online"></span>
      Active
    </span>
  </div>
  
  <p className="text-sm text-text-secondary mb-4">
    Card description goes here...
  </p>
  
  <div className="flex gap-2">
    <button className="btn-primary">Primary Action</button>
    <button className="btn-secondary">Secondary</button>
  </div>
</div>
```

### Form Example

```tsx
<form className="glass-card space-y-4">
  <div>
    <label className="block text-sm font-medium text-text mb-2">
      Email
    </label>
    <input 
      type="email" 
      className="input-glass w-full" 
      placeholder="you@example.com"
    />
  </div>
  
  <div>
    <label className="block text-sm font-medium text-text mb-2">
      Password
    </label>
    <input 
      type="password" 
      className="input-glass w-full" 
      placeholder="••••••••"
    />
  </div>
  
  <button type="submit" className="btn-primary w-full">
    Sign In
  </button>
</form>
```

## 🔧 Customization

### Adjusting Glass Opacity

```tsx
<!-- More transparent -->
<div className="bg-glass/50 backdrop-blur-glass">...</div>

<!-- Less transparent -->
<div className="bg-glass-light backdrop-blur-glass-lg">...</div>
```

### Custom Gradients

```tsx
<div className="bg-gradient-to-r from-primary via-secondary to-accent">
  Gradient Background
</div>

<h1 className="bg-gradient-to-r from-primary to-secondary bg-clip-text text-transparent">
  Gradient Text
</h1>
```

## 📚 Best Practices

1. **Layering**: Use different glass opacity levels to create depth
2. **Contrast**: Ensure text has sufficient contrast against glass backgrounds
3. **Consistency**: Use the same border-radius values throughout
4. **Performance**: Limit backdrop-blur usage on mobile devices
5. **Accessibility**: Maintain WCAG AA contrast ratios

## 🎯 Migration from Tactical Theme

| Old Class | New Class | Notes |
|-----------|-----------|-------|
| `.tactical-card` | `.glass-card` | Now uses glassmorphism |
| `.tactical-badge` | `.glass-badge` | Rounded-full shape |
| `.btn-primary` | `.btn-primary` | Now with gradient |
| `.input-tactical` | `.input-glass` | Glass effect added |
| `.tactical-table` | `.glass-table` | Glass header |

---

**Version**: 2.0.0  
**Design System**: Glassmorphism/Neumorphism  
**Last Updated**: 2026-04-11
