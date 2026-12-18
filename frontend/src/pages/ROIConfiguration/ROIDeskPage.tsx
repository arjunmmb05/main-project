import React, { useState, useEffect, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Grid,
  Save,
  RotateCcw,
  Plus,
  Trash2,
  Camera as CameraIcon,
  CheckCircle2,
  AlertCircle,
  MousePointer
} from 'lucide-react';
import api from '../../services/api';
import { Camera } from '../../types';

interface Point {
  x: number;
  y: number;
}

export const ROIDeskPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialCamParam = searchParams.get('camera_id');

  const [cameras, setCameras] = useState<Camera[]>([]);
  const [selectedCamId, setSelectedCamId] = useState<number | null>(
    initialCamParam ? Number(initialCamParam) : null
  );

  // Normalized Polygons: {"Desk 01": [{x, y}, ...]}
  const [polygons, setPolygons] = useState<Record<string, Point[]>>({});
  const [currentPoints, setCurrentPoints] = useState<Point[]>([]);
  const [selectedDeskId, setSelectedDeskId] = useState<string | null>(null);
  const [newDeskName, setNewDeskName] = useState<string>('');
  const [isDrawing, setIsDrawing] = useState<boolean>(false);

  // Feedback states
  const [statusMsg, setStatusMsg] = useState<{ text: string; type: 'success' | 'error' } | null>(null);
  const [loadingFrame, setLoadingFrame] = useState<boolean>(false);

  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const bgImageRef = useRef<HTMLImageElement | null>(null);

  // Fetch cameras
  useEffect(() => {
    const fetchCams = async () => {
      try {
        const res = await api.get('/cameras');
        setCameras(res.data);
        if (!selectedCamId && res.data.length > 0) {
          setSelectedCamId(res.data[0].camera_id);
        }
      } catch (e) {
        console.error('Failed to load cameras', e);
      }
    };
    fetchCams();
  }, []);

  // Fetch ROI config and frame snapshot when selected camera changes
  useEffect(() => {
    if (!selectedCamId) return;

    const loadCameraROI = async () => {
      try {
        setStatusMsg(null);
        setLoadingFrame(true);

        const res = await api.get(`/cameras/${selectedCamId}/roi`);
        const rawConfig = res.data.roi_config || {};
        const formatted: Record<string, Point[]> = {};
        for (const [k, pts] of Object.entries(rawConfig)) {
          formatted[k] = (pts as number[][]).map((pt) => ({ x: pt[0], y: pt[1] }));
        }
        setPolygons(formatted);

        // Load background still frame
        const img = new Image();
        img.crossOrigin = 'anonymous';
        img.src = `http://localhost:8000/api/cameras/${selectedCamId}/snapshot?t=${Date.now()}`;
        img.onload = () => {
          bgImageRef.current = img;
          setLoadingFrame(false);
          drawCanvas();
        };
        img.onerror = () => {
          setLoadingFrame(false);
          bgImageRef.current = null;
          drawCanvas();
        };
      } catch (e) {
        console.error('Error loading ROI config', e);
        setLoadingFrame(false);
      }
    };

    loadCameraROI();
  }, [selectedCamId]);

  // Redraw canvas whenever polygons or current points change
  useEffect(() => {
    drawCanvas();
  }, [polygons, currentPoints, selectedDeskId, isDrawing]);

  const drawCanvas = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const w = canvas.width;
    const h = canvas.height;

    ctx.clearRect(0, 0, w, h);

    // 1. Draw Camera Still Frame Background
    if (bgImageRef.current) {
      ctx.drawImage(bgImageRef.current, 0, 0, w, h);
    } else {
      ctx.fillStyle = '#1B2228';
      ctx.fillRect(0, 0, w, h);
      ctx.fillStyle = '#687B82';
      ctx.font = '13px Inter, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('Awaiting still frame acquisition from camera source...', w / 2, h / 2);
    }

    // 2. Draw Configured Polygons
    for (const [deskId, pts] of Object.entries(polygons)) {
      if (pts.length < 3) continue;
      const isSelected = deskId === selectedDeskId;

      ctx.beginPath();
      ctx.moveTo(pts[0].x * w, pts[0].y * h);
      for (let i = 1; i < pts.length; i++) {
        ctx.lineTo(pts[i].x * w, pts[i].y * h);
      }
      ctx.closePath();

      // Fill Overlay
      ctx.fillStyle = isSelected ? 'rgba(77, 131, 166, 0.45)' : 'rgba(67, 131, 106, 0.30)';
      ctx.fill();

      // Border
      ctx.strokeStyle = isSelected ? '#5CA0CD' : '#43836A';
      ctx.lineWidth = isSelected ? 3 : 2;
      ctx.stroke();

      // Draw Point Handles
      for (const pt of pts) {
        ctx.beginPath();
        ctx.arc(pt.x * w, pt.y * h, 4, 0, Math.PI * 2);
        ctx.fillStyle = '#FFFFFF';
        ctx.fill();
        ctx.strokeStyle = '#222B33';
        ctx.lineWidth = 1.5;
        ctx.stroke();
      }

      // Draw Desk Label
      const centerX = pts.reduce((sum, p) => sum + p.x, 0) / pts.length;
      const centerY = pts.reduce((sum, p) => sum + p.y, 0) / pts.length;

      ctx.fillStyle = 'rgba(32, 42, 50, 0.85)';
      const labelText = ` ${deskId} `;
      ctx.font = 'bold 12px Inter, sans-serif';
      const textWidth = ctx.measureText(labelText).width;
      ctx.fillRect(centerX * w - textWidth / 2, centerY * h - 10, textWidth, 20);

      ctx.fillStyle = '#FFFFFF';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(deskId, centerX * w, centerY * h);
    }

    // 3. Draw Currently Drawing Polygon
    if (currentPoints.length > 0) {
      ctx.beginPath();
      ctx.moveTo(currentPoints[0].x * w, currentPoints[0].y * h);
      for (let i = 1; i < currentPoints.length; i++) {
        ctx.lineTo(currentPoints[i].x * w, currentPoints[i].y * h);
      }

      ctx.strokeStyle = '#C28A36';
      ctx.lineWidth = 2;
      ctx.setLineDash([4, 4]);
      ctx.stroke();
      ctx.setLineDash([]);

      for (const pt of currentPoints) {
        ctx.beginPath();
        ctx.arc(pt.x * w, pt.y * h, 5, 0, Math.PI * 2);
        ctx.fillStyle = '#C28A36';
        ctx.fill();
      }
    }
  };

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!isDrawing) return;

    const canvas = canvasRef.current;
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();
    const x = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const y = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));

    setCurrentPoints((prev) => [...prev, { x, y }]);
  };

  const completePolygon = () => {
    if (currentPoints.length < 3) {
      setStatusMsg({ text: 'A desk polygon must have at least 3 points.', type: 'error' });
      return;
    }
    const name = newDeskName.trim() || `Desk 0${Object.keys(polygons).length + 1}`;
    setPolygons((prev) => ({
      ...prev,
      [name]: currentPoints
    }));
    setCurrentPoints([]);
    setIsDrawing(false);
    setNewDeskName('');
    setStatusMsg({ text: `Desk '${name}' boundary added. Remember to save changes.`, type: 'success' });
  };

  const cancelDrawing = () => {
    setCurrentPoints([]);
    setIsDrawing(false);
  };

  const deletePolygon = (deskId: string) => {
    setPolygons((prev) => {
      const copy = { ...prev };
      delete copy[deskId];
      return copy;
    });
    if (selectedDeskId === deskId) setSelectedDeskId(null);
  };

  const handleSaveConfig = async () => {
    if (!selectedCamId) return;

    // Convert Point[] to [[x, y], ...]
    const payloadRois: Record<string, number[][]> = {};
    for (const [k, pts] of Object.entries(polygons)) {
      payloadRois[k] = pts.map((p) => [Number(p.x.toFixed(4)), Number(p.y.toFixed(4))]);
    }

    try {
      await api.put(`/cameras/${selectedCamId}/roi`, { rois: payloadRois });
      setStatusMsg({ text: 'Desk ROI layout configuration saved and propagated to edge engine.', type: 'success' });
    } catch (err: any) {
      setStatusMsg({ text: err.response?.data?.detail || 'Failed to save ROI layout', type: 'error' });
    }
  };

  const autoGenerateDemoGrid = () => {
    const demoGrid: Record<string, Point[]> = {
      'Desk 01': [{ x: 0.08, y: 0.20 }, { x: 0.32, y: 0.20 }, { x: 0.32, y: 0.52 }, { x: 0.08, y: 0.52 }],
      'Desk 02': [{ x: 0.38, y: 0.20 }, { x: 0.62, y: 0.20 }, { x: 0.62, y: 0.52 }, { x: 0.38, y: 0.52 }],
      'Desk 03': [{ x: 0.68, y: 0.20 }, { x: 0.92, y: 0.20 }, { x: 0.92, y: 0.52 }, { x: 0.68, y: 0.52 }],
      'Desk 04': [{ x: 0.08, y: 0.58 }, { x: 0.32, y: 0.58 }, { x: 0.32, y: 0.90 }, { x: 0.08, y: 0.90 }],
      'Desk 05': [{ x: 0.38, y: 0.58 }, { x: 0.62, y: 0.58 }, { x: 0.62, y: 0.90 }, { x: 0.38, y: 0.90 }],
      'Desk 06': [{ x: 0.68, y: 0.58 }, { x: 0.92, y: 0.58 }, { x: 0.92, y: 0.90 }, { x: 0.68, y: 0.90 }],
    };
    setPolygons(demoGrid);
    setStatusMsg({ text: 'Standard 6-desk institutional layout applied. Click Save Configuration to commit.', type: 'success' });
  };

  return (
    <div className="space-y-5">
      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-text-primary tracking-tight">Desk Region of Interest (ROI) Mapping</h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Calibrate normalized polygonal bounds around student desks. Only configured desk regions are subjected to behavioural scoring.
          </p>
        </div>

        {/* Camera Selector and Save */}
        <div className="flex items-center gap-3">
          <select
            value={selectedCamId || ''}
            onChange={(e) => setSelectedCamId(Number(e.target.value))}
            className="text-xs py-2 px-3 rounded border border-border bg-surface font-semibold text-text-primary focus:outline-none"
          >
            {cameras.map((c) => (
              <option key={c.camera_id} value={c.camera_id}>
                {c.camera_name} ({c.hall})
              </option>
            ))}
          </select>

          <button
            onClick={autoGenerateDemoGrid}
            className="px-3 py-2 rounded border border-border bg-surface hover:bg-background text-xs font-semibold text-text-secondary transition-colors"
          >
            Load 6-Desk Preset
          </button>

          <button
            onClick={handleSaveConfig}
            className="flex items-center gap-1.5 px-4 py-2 rounded bg-primary hover:bg-primary-hover text-white text-xs font-semibold shadow-sm transition-colors"
          >
            <Save className="w-4 h-4" />
            <span>Save Configuration</span>
          </button>
        </div>
      </div>

      {statusMsg && (
        <div className={`p-3 rounded text-xs flex items-center gap-2 border ${
          statusMsg.type === 'success'
            ? 'bg-status-success-bg text-status-success border-status-success/30'
            : 'bg-status-critical-bg text-status-critical border-status-critical/30'
        }`}>
          {statusMsg.type === 'success' ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <AlertCircle className="w-4 h-4 shrink-0" />}
          <span>{statusMsg.text}</span>
        </div>
      )}

      {/* Workspace Area: Left Canvas, Right Desk List */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-5">
        {/* Canvas Workspace (3 cols) */}
        <div className="lg:col-span-3 bg-surface rounded border border-border shadow-sm overflow-hidden flex flex-col">
          {/* Canvas Sub-header */}
          <div className="h-10 bg-background/50 border-b border-border px-4 flex items-center justify-between text-xs">
            <div className="flex items-center gap-2">
              <MousePointer className="w-3.5 h-3.5 text-text-muted" />
              <span className="font-semibold text-text-primary">Interactive Calibration Workspace</span>
              <span className="text-text-muted text-[11px]">(Click points to outline desk polygon)</span>
            </div>

            {/* Drawing controls */}
            <div className="flex items-center gap-2">
              {isDrawing ? (
                <>
                  <input
                    type="text"
                    value={newDeskName}
                    onChange={(e) => setNewDeskName(e.target.value)}
                    placeholder="Desk Label (e.g. Desk 01)"
                    className="py-1 px-2 text-xs rounded border border-border bg-surface focus:outline-none"
                  />
                  <button
                    onClick={completePolygon}
                    className="px-2.5 py-1 rounded bg-status-success text-white text-xs font-semibold"
                  >
                    Finish Polygon ({currentPoints.length} pts)
                  </button>
                  <button
                    onClick={cancelDrawing}
                    className="px-2.5 py-1 rounded bg-background border border-border text-xs text-text-secondary hover:text-text-primary"
                  >
                    Cancel
                  </button>
                </>
              ) : (
                <button
                  onClick={() => setIsDrawing(true)}
                  className="flex items-center gap-1.5 px-3 py-1 rounded bg-primary text-white text-xs font-semibold hover:bg-primary-hover"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Draw New Desk ROI</span>
                </button>
              )}
            </div>
          </div>

          {/* HTML5 Canvas */}
          <div className="p-4 flex items-center justify-center bg-[#141A1F]">
            <canvas
              ref={canvasRef}
              width={960}
              height={540}
              onClick={handleCanvasClick}
              className={`rounded border border-border shadow-md max-w-full h-auto ${
                isDrawing ? 'cursor-crosshair' : 'cursor-default'
              }`}
            />
          </div>
        </div>

        {/* Desk List & Management (1 col) */}
        <div className="bg-surface rounded border border-border shadow-sm p-4 flex flex-col">
          <h3 className="text-xs font-bold text-text-primary uppercase tracking-wider mb-3 pb-2 border-b border-border">
            Configured Desks ({Object.keys(polygons).length})
          </h3>

          <div className="flex-1 overflow-y-auto space-y-2">
            {Object.keys(polygons).length === 0 ? (
              <div className="text-center py-10 text-xs text-text-muted">
                No desk ROIs mapped. Click "Draw New Desk ROI" or load the 6-desk preset.
              </div>
            ) : (
              Object.entries(polygons).map(([name, pts]) => (
                <div
                  key={name}
                  onClick={() => setSelectedDeskId(name)}
                  className={`p-3 rounded border text-xs flex items-center justify-between cursor-pointer transition-colors ${
                    selectedDeskId === name
                      ? 'bg-[#EAEFF1] border-primary text-primary font-bold'
                      : 'bg-background/50 border-border text-text-primary hover:bg-background'
                  }`}
                >
                  <div>
                    <div className="font-semibold">{name}</div>
                    <div className="text-[10px] text-text-secondary font-mono">
                      {pts.length} coordinate points
                    </div>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      deletePolygon(name);
                    }}
                    className="p-1 rounded text-text-muted hover:text-status-critical hover:bg-status-critical-bg transition-colors"
                    title="Delete Desk"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>

          <div className="pt-3 border-t border-border mt-3 text-[11px] text-text-muted">
            Coordinates are stored normalized (0.0 to 1.0) so your desk layout adapts accurately across camera resolutions.
          </div>
        </div>
      </div>
    </div>
  );
};
