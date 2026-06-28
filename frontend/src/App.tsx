import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Dashboard from './pages/Dashboard';
import Regulations from './pages/Regulations';
import Obligations from './pages/Obligations';
import Documents from './pages/Documents';
import KYC from './pages/KYC';
import Audit from './pages/Audit';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/regulations" element={<Regulations />} />
        <Route path="/obligations" element={<Obligations />} />
        <Route path="/documents" element={<Documents />} />
        <Route path="/kyc" element={<KYC />} />
        <Route path="/audit" element={<Audit />} />
      </Routes>
    </BrowserRouter>
  );
}
