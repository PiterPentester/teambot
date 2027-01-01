import { Header } from './components/Header';
import { Hero } from './components/Hero';
import { FeatureHighlights } from './components/FeatureHighlights';
import { RoleSimulator } from './components/RoleSimulator';
import { CommandReference } from './components/CommandReference';
import { SetupGuide } from './components/SetupGuide';
import { Footer } from './components/Footer';

export default function App() {
  return (
    <div className="min-h-screen bg-[#0B0C0E] text-[#F2F3F5] flex flex-col">
      <Header />
      <main className="flex-1">
        <Hero />
        <FeatureHighlights />
        <RoleSimulator />
        <CommandReference />
        <SetupGuide />
      </main>
      <Footer />
    </div>
  );
}
