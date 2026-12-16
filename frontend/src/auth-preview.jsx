import React, { useState } from 'react'
import { createRoot } from 'react-dom/client'
import AuthScreen from './components/AuthScreen'
import './style.css'
import './workspace-theme.css'

function Preview() {
  const [mode, setMode] = useState(location.hash === '#signup' ? 'signup' : 'login')
  return <>
    <div role="note" style={{ padding: '10px 16px', background: '#f5f0ff', color: '#4135b0', textAlign: 'center', fontSize: 13 }}>
      Design preview — use dummy details only. Authentication is not connected.
    </div>
    <AuthScreen mode={mode} onModeChange={setMode} onAuthenticate={async () => {
      throw { userMessage: 'Form validation passed. This design preview does not connect to authentication.' }
    }} />
  </>
}
createRoot(document.getElementById('root')).render(<Preview />)
