import Landing from './pages/Landing.jsx'
import TearSheet from './pages/TearSheet.jsx'

export default function App() {
  const path = window.location.pathname;
  if (path === '/tearsheet' || path === '/tearsheet/') return <TearSheet />;
  return <Landing />;
}
