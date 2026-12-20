# Xiaozhi Tactical - Next.js Frontend

Modern, high-performance frontend for Xiaozhi RAG document lookup system with **Tactical Intelligence** design system.

## Tech Stack

- **Framework**: Next.js 14 (App Router)
- **Language**: TypeScript
- **Styling**: Tailwind CSS
- **UI Components**: Custom Tactical Design System
- **State Management**: Zustand
- **HTTP Client**: Axios
- **Animation**: Framer Motion
- **Icons**: Material Symbols Outlined

## Design System

Based on "The Tactical Architect" specification:
- **Dark theme** with surface layering (no 1px borders)
- **Typography**: Inter font family
- **Colors**: Blue-toned tactical palette
- **Glass effects** & gradient accents
- **High information density**
- **"Command and Control"** aesthetic

## Project Structure

```
xiaozhi-nextjs/
├── src/
│   ├── app/                    # Next.js App Router pages
│   │   ├── layout.tsx          # Root layout
│   │   ├── page.tsx            # Home page
│   │   ├── globals.css         # Global styles + Tactical theme
│   │   ├── chat/               # Chat interface
│   │   ├── dashboard/          # Admin dashboard
│   │   ├── hardware/           # Hardware management
│   │   └── api/                # API routes (optional)
│   │
│   ├── components/             # React components
│   │   ├── Sidebar.tsx         # Left navigation
│   │   ├── TopBar.tsx          # Top navigation bar
│   │   ├── ChatBubble.tsx      # Chat message bubble
│   │   ├── SourceCard.tsx      # Document source card
│   │   ├── TacticalCard.tsx    # Generic card component
│   │   └── ...
│   │
│   ├── lib/                    # Utilities & helpers
│   │   ├── api.ts              # API client
│   │   ├── auth.ts             # Authentication
│   │   └── store.ts            # Zustand store
│   │
│   └── types/                  # TypeScript types
│       └── index.ts
│
├── public/                     # Static assets
├── tailwind.config.ts          # Tailwind configuration
├── tsconfig.json               # TypeScript configuration
└── package.json                # Dependencies
```

## Getting Started

### 1. Install Dependencies

```bash
npm install
```

### 2. Run Development Server

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

### 3. Build for Production

```bash
npm run build
npm start
```

## Backend Integration

This frontend connects to the Python Flask backend API:

### Backend API Endpoints

```
POST   /api/auth/login          # Login
POST   /api/auth/register       # Register
GET    /api/auth/me             # Get current user
POST   /api/auth/logout         # Logout

GET    /api/search              # Search documents
POST   /api/search              # Advanced search
GET    /api/history             # Search history
GET    /api/documents           # List documents
POST   /api/documents           # Upload document
DELETE /api/documents/:id       # Delete document

GET    /api/admin/dashboard     # Dashboard stats
GET    /api/admin/users         # User management
GET    /api/admin/logs          # System logs
```

### Environment Variables

Create `.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:5000
NEXT_PUBLIC_APP_NAME=Xiaozhi Core
```

## Key Features

### 1. Chat Interface (`/chat`)
- Real-time document search
- Chat-style UI with user/system bubbles
- Source cards with similarity scores
- Search history
- Intent analysis display

### 2. Admin Dashboard (`/dashboard`)
- Bento grid layout
- System statistics
- User management
- Document management
- Usage analytics

### 3. Hardware Management (`/hardware`)
- ESP32 device monitoring
- Firmware version control
- MCP tool configuration
- Real-time WebSocket logs

### 4. Tactical Design Components

**Chat Bubble**:
```tsx
<div className="chat-bubble-user">User message</div>
<div className="chat-bubble-system">System response</div>
```

**Source Card**:
```tsx
<div className="source-card">
  <div className="score-badge">0.95</div>
  <h3>Document Title</h3>
  <p>Content preview...</p>
</div>
```

**Tactical Badge**:
```tsx
<span className="tactical-badge success">
  <span className="status-dot online"></span>
  ONLINE
</span>
```

**Tactical Card**:
```tsx
<div className="tactical-card">
  <h3>Card Title</h3>
  <p>Card content...</p>
</div>
```

## Color Palette

```css
/* Primary */
--primary: #bcc7de
--primary-dim: #aeb9d0
--primary-container: #3c475a

/* Surface Hierarchy */
--surface: #070d1f
--surface-container-low: #09122b
--surface-container: #0a1839
--surface-container-high: #0b1d48
--surface-container-highest: #0a2257

/* Tertiary (High Contrast) */
--tertiary: #ebf1ff

/* Error */
--error: #ee7d77
--error-container: #7f2927

/* Outline */
--outline: #6073ad
--outline-variant: #32457c
```

## Typography Scale

- **Display Large**: 3.5rem, 900 weight
- **Headline Large**: 2rem, 700 weight
- **Title Medium**: 1.125rem, 600 weight
- **Body Medium**: 0.875rem, 400 weight
- **Label Small**: 0.6875rem, 500 weight

## Responsive Design

- **Desktop**: Full sidebar + main content
- **Tablet**: Collapsible sidebar
- **Mobile**: Bottom navigation bar

## Development Guidelines

### 1. Component Structure
- Use TypeScript for all components
- Follow "use client" directive for client components
- Keep components small and focused

### 2. Styling
- Use Tailwind utility classes
- Follow Tactical design system
- No inline styles
- Use custom classes from `globals.css`

### 3. State Management
- Use Zustand for global state
- Use React hooks for local state
- Keep state minimal

### 4. API Integration
- Use Axios for HTTP requests
- Handle errors gracefully
- Show loading states
- Cache responses when appropriate

## Deployment

### Vercel (Recommended)
```bash
npm install -g vercel
vercel
```

### Docker
```dockerfile
FROM node:18-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
RUN npm run build
EXPOSE 3000
CMD ["npm", "start"]
```

## Contributing

1. Follow the Tactical design system specification
2. Write TypeScript with strict types
3. Test on multiple screen sizes
4. Ensure accessibility (ARIA labels, keyboard navigation)

## License

MIT

---

**Created by**: Cascade AI  
**Date**: 2026-04-11  
**Version**: 1.0.0
