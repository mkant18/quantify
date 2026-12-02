import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'

// Office.onReady fires only inside an Office host; outside Word we render directly.
const render = () =>
  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <App />
    </StrictMode>,
  )
if (typeof Office !== 'undefined') Office.onReady(render)
else render()
