import React from "react";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

export const PrintSizeForm = ({ units, width, height, unit, ppi, onChange }) => (
  <div data-testid="print-size-form">
    <h4 className="font-heading text-lg font-semibold text-slate-900">Final Print Size</h4>
    <p className="mt-1 text-sm text-slate-500">Enter the physical size you want to print at.</p>

    <div className="mt-5 grid grid-cols-1 sm:grid-cols-4 gap-4">
      <div>
        <label htmlFor="print-width" className="text-xs font-mono uppercase tracking-widest text-slate-500">Width</label>
        <Input
          id="print-width"
          type="number"
          min="0"
          step="any"
          value={width}
          onChange={(e) => onChange({ printWidth: e.target.value })}
          placeholder="e.g. 20"
          className="mt-1.5 rounded-lg border-slate-300"
          data-testid="print-width-input"
        />
      </div>
      <div>
        <label htmlFor="print-height" className="text-xs font-mono uppercase tracking-widest text-slate-500">Height</label>
        <Input
          type="number"
          min="0"
          step="any"
          id="print-height"
          value={height}
          onChange={(e) => onChange({ printHeight: e.target.value })}
          placeholder="e.g. 10"
          className="mt-1.5 rounded-lg border-slate-300"
          data-testid="print-height-input"
        />
      </div>
      <div>
        <label htmlFor="print-unit" className="text-xs font-mono uppercase tracking-widest text-slate-500">Unit</label>
        <Select value={unit} onValueChange={(v) => onChange({ printUnit: v })}>
          <SelectTrigger id="print-unit" className="mt-1.5 rounded-lg border-slate-300 bg-white" data-testid="print-unit-select">
            <SelectValue />
          </SelectTrigger>
          <SelectContent className="bg-white">
            {units.map((u) => (
              <SelectItem key={u.value} value={u.value} data-testid={`unit-${u.value}`}>
                {u.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <div>
        <label htmlFor="target-ppi" className="text-xs font-mono uppercase tracking-widest text-slate-500">
          Target PPI
        </label>
        <Input
          id="target-ppi"
          type="number"
          min="0"
          step="any"
          value={ppi}
          onChange={(event) => onChange({ targetPpi: event.target.value })}
          placeholder="e.g. 75"
          className="mt-1.5 rounded-lg border-slate-300"
        />
      </div>
    </div>
  </div>
);
