import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './styles/base.css';
import './styles/sidebar.css';
import './styles/docs.css';
import './styles/status.css';
import './styles/editor.css';
import './styles/data.css';
import './styles/modal.css';
import './styles/markdown.css';

const root = document.getElementById('root');
if (!root) throw new Error('缺少 #root 挂载点');

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
