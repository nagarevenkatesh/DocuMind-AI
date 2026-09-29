# DocuMind AI — React Frontend Dashboard

Professional, responsive React + Vite single-page application for **DocuMind AI** (Agentic RAG-Based Document Intelligence Platform).

---

## 🚀 Technology Stack

- **Framework**: React 18 + Vite 6
- **Routing**: React Router 7 (Protected route architecture)
- **Styling**: Tailwind CSS 3 (Dark SaaS aesthetic, responsive flex/grid layouts, glassmorphism)
- **Icons**: Lucide React
- **HTTP Client**: Axios (with Bearer token injection and 401 unauthenticated redirect interception)
- **State Management**: React Context (`AuthContext` for JWT lifecycle)

---

## 📁 Architecture & Structure

```text
frontend/
├── src/
│   ├── components/
│   │   ├── Auth/
│   │   │   └── ProtectedRoute.jsx
│   │   ├── Chat/
│   │   │   ├── ChatMessage.jsx
│   │   │   ├── ChatWindow.jsx
│   │   │   ├── ConversationList.jsx
│   │   │   └── SourceCitation.jsx
│   │   ├── Common/
│   │   │   ├── Badge.jsx
│   │   │   ├── Button.jsx
│   │   │   ├── EmptyState.jsx
│   │   │   ├── ErrorMessage.jsx
│   │   │   ├── Input.jsx
│   │   │   ├── LoadingSpinner.jsx
│   │   │   └── Modal.jsx
│   │   ├── Documents/
│   │   │   ├── DocumentCard.jsx
│   │   │   ├── DocumentDetailsModal.jsx
│   │   │   ├── DocumentList.jsx
│   │   │   └── DocumentUpload.jsx
│   │   ├── Layout/
│   │   │   ├── AppLayout.jsx
│   │   │   ├── Header.jsx
│   │   │   └── Sidebar.jsx
│   │   ├── Summary/
│   │   │   └── SummaryViewer.jsx
│   │   └── Compare/
│   │       └── ComparisonViewer.jsx
│   ├── context/
│   │   └── AuthContext.jsx
│   ├── pages/
│   │   ├── LoginPage.jsx
│   │   ├── RegisterPage.jsx
│   │   ├── DashboardPage.jsx
│   │   ├── DocumentsPage.jsx
│   │   ├── ChatPage.jsx
│   │   ├── SummarizePage.jsx
│   │   ├── ComparePage.jsx
│   │   └── NotFoundPage.jsx
│   ├── services/
│   │   ├── api.js
│   │   ├── authService.js
│   │   ├── chatService.js
│   │   ├── comparisonService.js
│   │   ├── conversationService.js
│   │   ├── documentService.js
│   │   └── summaryService.js
│   ├── App.jsx
│   ├── index.css
│   └── main.jsx
├── .env.example
├── index.html
├── package.json
├── postcss.config.js
├── tailwind.config.js
└── vite.config.js
```

---

## ⚙️ Environment Configuration

Create a `.env` file in `frontend/` (based on `.env.example`):

```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

---

## 🛠️ Installation & Development

### 1. Install Dependencies
```bash
npm install
```

### 2. Start Development Server
```bash
npm run dev
```
The app will be available at: `http://localhost:5173`

### 3. Build Production Bundle
```bash
npm run build
```

---

## 🌐 Routes & Workflows

| Route | Access | Description |
|---|---|---|
| `/login` | Public | User sign-in with email & password |
| `/register` | Public | New user registration with password validation |
| `/dashboard` | Protected | Platform metrics, chunk counts, recent documents |
| `/documents` | Protected | Multi-format upload (.pdf, .docx, .txt, .md, .csv), chunk inspections, delete |
| `/chat` | Protected | Multi-turn conversational chat, context resolution, source citations |
| `/summarize` | Protected | Grounded document executive summarization |
| `/compare` | Protected | Cross-document comparison and conflict/inconsistency detection |
