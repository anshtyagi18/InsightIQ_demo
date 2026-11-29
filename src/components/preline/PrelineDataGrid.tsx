/**
 * Preline UI Data Table Component
 * Styled in Pure Smooth Z-Black (#0e0e11) with crisp zinc-800 separators.
 */

import React, { useState, useMemo } from 'react';
import { 
  Search, 
  ChevronUp, 
  ChevronDown, 
  ChevronsUpDown, 
  ChevronLeft, 
  ChevronRight,
  Download,
  AlertCircle,
  CheckCircle2,
  Filter,
  Wand2,
  RefreshCw,
  X,
  Layers,
  Table
} from 'lucide-react';
import { ColumnProfile } from '@/services/data-intelligence.service';

interface PrelineDataGridProps {
  data: Record<string, any>[];
  columns: ColumnProfile[];
  totalRows: number;
  onExportCsv?: () => void;
  filterQuery?: string | null;
  gridFilter?: 'all' | 'schema' | 'missing' | 'duplicates';
  onClearFilter?: () => void;
  onFixMissing?: () => void;
  onRemoveDuplicates?: () => void;
  isCleaning?: boolean;
}

export const PrelineDataGrid: React.FC<PrelineDataGridProps> = ({
  data,
  columns,
  totalRows,
  onExportCsv,
  filterQuery,
  gridFilter = 'all',
  onClearFilter,
  onFixMissing,
  onRemoveDuplicates,
  isCleaning = false,
}) => {
  const [searchTerm, setSearchTerm] = useState('');
  const [sortColumn, setSortColumn] = useState<string | null>(null);
  const [sortDirection, setSortDirection] = useState<'asc' | 'desc'>('asc');
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const handleSort = (colName: string) => {
    if (sortColumn === colName) {
      if (sortDirection === 'asc') setSortDirection('desc');
      else {
        setSortColumn(null);
        setSortDirection('asc');
      }
    } else {
      setSortColumn(colName);
      setSortDirection('asc');
    }
  };

  const processedData = useMemo(() => {
    let list = [...data];

    // Filter by KPI strip click
    if (gridFilter === 'missing') {
      list = list.filter((row) =>
        Object.values(row).some(
          (val) => val === null || val === undefined || val === '' || String(val).toLowerCase() === 'nan' || String(val).toLowerCase() === 'null'
        )
      );
    } else if (gridFilter === 'duplicates') {
      // Find duplicate rows
      const counts = new Map<string, number>();
      list.forEach((row) => {
        // Strip ids if needed or compare key fields
        const key = JSON.stringify(row);
        counts.set(key, (counts.get(key) || 0) + 1);
      });
      list = list.filter((row) => (counts.get(JSON.stringify(row)) || 0) > 1);
    }

    // Optional query filter
    if (filterQuery && filterQuery.trim()) {
      const fq = filterQuery.toLowerCase();
      list = list.filter((row) =>
        Object.values(row).some(
          (val) => val !== null && val !== undefined && String(val).toLowerCase().includes(fq)
        )
      );
    }

    if (searchTerm.trim()) {
      const q = searchTerm.toLowerCase();
      list = list.filter((row) =>
        Object.values(row).some(
          (val) => val !== null && val !== undefined && String(val).toLowerCase().includes(q)
        )
      );
    }

    if (sortColumn) {
      list.sort((a, b) => {
        const valA = a[sortColumn];
        const valB = b[sortColumn];
        if (valA === null || valA === undefined) return 1;
        if (valB === null || valB === undefined) return -1;
        if (typeof valA === 'number' && typeof valB === 'number') {
          return sortDirection === 'asc' ? valA - valB : valB - valA;
        }
        return sortDirection === 'asc'
          ? String(valA).localeCompare(String(valB))
          : String(valB).localeCompare(String(valA));
      });
    }

    return list;
  }, [data, searchTerm, filterQuery, gridFilter, sortColumn, sortDirection]);

  const totalPages = Math.ceil(processedData.length / pageSize) || 1;
  const paginatedData = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return processedData.slice(start, start + pageSize);
  }, [processedData, currentPage, pageSize]);

  return (
    <div className="bg-[#0e0e11] border border-[#27272a] rounded-xl overflow-hidden shadow-xs flex flex-col transition-colors">
      {/* Header Toolbar */}
      <div className="p-4 border-b border-[#27272a] flex flex-wrap items-center justify-between gap-3 bg-[#0e0e11]">
        <div className="flex items-center gap-2 flex-1 max-w-sm">
          <div className="relative w-full">
            <Search className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search records..."
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
              className="w-full bg-[#141418] border border-[#27272a] rounded-lg pl-9 pr-3 py-1.5 text-xs text-zinc-100 placeholder-zinc-500 focus:outline-none focus:border-blue-500 transition-all"
            />
          </div>
          {searchTerm && (
            <button
              onClick={() => setSearchTerm('')}
              className="text-xs text-zinc-400 hover:text-zinc-100"
            >
              Clear
            </button>
          )}
        </div>

        <div className="flex items-center gap-3">
          <select
            value={pageSize}
            onChange={(e) => {
              setPageSize(Number(e.target.value));
              setCurrentPage(1);
            }}
            className="text-xs bg-[#141418] border border-[#27272a] rounded-lg px-2.5 py-1.5 text-zinc-300 focus:outline-none focus:border-blue-500"
          >
            <option value={10}>10 per page</option>
            <option value={20}>20 per page</option>
            <option value={50}>50 per page</option>
          </select>

          {onExportCsv && (
            <button
              onClick={onExportCsv}
              className="inline-flex items-center gap-1.5 text-xs font-medium bg-[#141418] hover:bg-[#1b1b22] border border-[#27272a] px-3 py-1.5 rounded-lg text-zinc-300 transition-colors"
            >
              <Download className="w-3.5 h-3.5 text-zinc-400" />
              <span>Export CSV</span>
            </button>
          )}
        </div>
      </div>

      {/* Active Filter Banner from KPI Strip */}
      {gridFilter !== 'all' && (
        <div className="px-4 py-2.5 bg-blue-950/20 border-b border-blue-500/20 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-blue-600/20 text-blue-400 font-semibold border border-blue-500/30">
              <Filter className="w-3 h-3" />
              {gridFilter === 'missing' && `Filtered: Rows with Missing Values (${processedData.length} records)`}
              {gridFilter === 'duplicates' && `Filtered: Duplicate Rows (${processedData.length} records)`}
              {gridFilter === 'schema' && `Column Schema & Types Inspector (${columns.length} columns)`}
            </span>
            <span className="text-zinc-400 hidden sm:inline">
              {gridFilter === 'missing' && 'Showing records containing null, blank, or empty fields'}
              {gridFilter === 'duplicates' && 'Showing repeated or redundant records'}
              {gridFilter === 'schema' && 'Detailed column-level data health and statistics'}
            </span>
          </div>

          <div className="flex items-center gap-2">
            {gridFilter === 'missing' && onFixMissing && (
              <button
                onClick={onFixMissing}
                disabled={isCleaning}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition-all disabled:opacity-50 cursor-pointer"
              >
                <Wand2 className="w-3 h-3" />
                <span>Fix All Missing Values</span>
              </button>
            )}
            {gridFilter === 'duplicates' && onRemoveDuplicates && (
              <button
                onClick={onRemoveDuplicates}
                disabled={isCleaning}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition-all disabled:opacity-50 cursor-pointer"
              >
                <RefreshCw className="w-3 h-3" />
                <span>Remove All Duplicates</span>
              </button>
            )}
            {onClearFilter && (
              <button
                onClick={onClearFilter}
                className="inline-flex items-center gap-1 text-xs text-zinc-300 hover:text-zinc-100 bg-[#141418] hover:bg-[#1c1c24] border border-[#27272a] px-2.5 py-1 rounded-md transition-colors cursor-pointer"
              >
                <X className="w-3 h-3" />
                <span>Show All Records</span>
              </button>
            )}
          </div>
        </div>
      )}

      {/* Schema View or Regular Table */}
      {gridFilter === 'schema' ? (
        <div className="overflow-x-auto flex-1 p-4">
          <table className="min-w-full divide-y divide-[#27272a] text-left text-xs leading-relaxed">
            <thead className="bg-[#141418] text-zinc-300 font-semibold select-none">
              <tr>
                <th className="py-2.5 px-3">Column Name</th>
                <th className="py-2.5 px-3">Type</th>
                <th className="py-2.5 px-3">Missing Cells</th>
                <th className="py-2.5 px-3">Unique Values</th>
                <th className="py-2.5 px-3">Outliers</th>
                <th className="py-2.5 px-3">Summary Stats (Min / Median / Max)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#27272a]/60 bg-[#0e0e11]">
              {columns.map((col) => (
                <tr key={col.name} className="hover:bg-[#141418] transition-colors">
                  <td className="py-2.5 px-3 font-semibold text-zinc-100 font-mono">{col.name}</td>
                  <td className="py-2.5 px-3">
                    <span className="px-2 py-0.5 rounded text-[11px] font-mono bg-blue-600/15 text-blue-400 border border-blue-500/20 font-semibold">
                      {col.type.toUpperCase()}
                    </span>
                  </td>
                  <td className="py-2.5 px-3">
                    {col.missing_count > 0 ? (
                      <span className="text-amber-400 font-medium">{col.missing_count} nulls</span>
                    ) : (
                      <span className="text-emerald-400 flex items-center gap-1 font-medium">
                        <CheckCircle2 className="w-3 h-3" /> 0 (100% clean)
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 px-3 text-zinc-300 font-mono">{col.unique_count ?? 'N/A'}</td>
                  <td className="py-2.5 px-3 text-zinc-300 font-mono">{col.outliers_count ?? 0}</td>
                  <td className="py-2.5 px-3 text-zinc-400 font-mono text-[11px]">
                    {col.stats ? `${col.stats.min ?? '-'} / ${col.stats.median ?? '-'} / ${col.stats.max ?? '-'}` : 'Categorical / Text'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        /* Regular Table Container */
        <div className="overflow-x-auto flex-1">
          <table className="min-w-full divide-y divide-[#27272a] text-left text-sm leading-relaxed">
          <thead className="bg-[#141418] text-zinc-300 font-semibold select-none">
            <tr>
              <th className="py-3 px-4 w-12 text-center text-zinc-400 font-mono text-xs">#</th>
              {columns.map((col) => {
                const isSorted = sortColumn === col.name;
                return (
                  <th
                    key={col.name}
                    onClick={() => handleSort(col.name)}
                    className="py-3 px-4 cursor-pointer hover:bg-[#1b1b22] transition-colors whitespace-nowrap"
                  >
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-zinc-100">{col.name}</span>
                      <span className="text-xs font-mono px-2 py-0.5 rounded bg-[#22222a] text-zinc-300 border border-[#27272a] font-medium">
                        {col.type.slice(0, 3).toUpperCase()}
                      </span>
                      {isSorted ? (
                        sortDirection === 'asc' ? (
                          <ChevronUp className="w-3.5 h-3.5 text-blue-400 ml-auto" />
                        ) : (
                          <ChevronDown className="w-3.5 h-3.5 text-blue-400 ml-auto" />
                        )
                      ) : (
                        <ChevronsUpDown className="w-3 h-3 text-zinc-500 opacity-60 ml-auto hover:opacity-100" />
                      )}
                    </div>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#27272a]/60 bg-[#0e0e11]">
            {paginatedData.length === 0 ? (
              <tr>
                <td colSpan={columns.length + 1} className="py-12 text-center text-zinc-400 text-sm">
                  No matching records found.
                </td>
              </tr>
            ) : (
              paginatedData.map((row, idx) => {
                const rowNum = (currentPage - 1) * pageSize + idx + 1;
                return (
                  <tr key={idx} className="hover:bg-[#141418] transition-colors">
                    <td className="py-3 px-4 text-center text-zinc-400 font-mono text-xs">
                      {rowNum}
                    </td>
                    {columns.map((col) => {
                      const val = row[col.name];
                      const isNull = val === null || val === undefined || val === '';

                      return (
                        <td key={col.name} className="py-3 px-4 whitespace-nowrap text-zinc-100 text-sm">
                          {isNull ? (
                            <span className="inline-flex items-center gap-1.5 text-xs text-amber-300 font-sans italic bg-amber-500/15 px-2 py-0.5 rounded border border-amber-500/30">
                              <AlertCircle className="w-3 h-3" />
                              null
                            </span>
                          ) : typeof val === 'number' ? (
                            <span className="font-mono text-zinc-100 font-medium">
                              {val.toLocaleString()}
                            </span>
                          ) : (
                            <span className="text-zinc-200">{String(val)}</span>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
      )}

      {/* Pagination Footer */}
      <div className="p-3.5 border-t border-[#27272a] bg-[#0e0e11] flex items-center justify-between text-xs text-zinc-400">
        <div>
          Showing <span className="font-semibold text-zinc-200">{paginatedData.length}</span> of{' '}
          <span className="font-semibold text-zinc-200">{processedData.length}</span> entries
        </div>

        <div className="flex items-center gap-1">
          <button
            onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
            disabled={currentPage === 1}
            className="p-1.5 rounded-lg border border-[#27272a] bg-[#141418] hover:bg-[#1b1b22] disabled:opacity-30 disabled:cursor-not-allowed text-zinc-300"
          >
            <ChevronLeft className="w-4 h-4" />
          </button>

          <span className="px-3 font-medium text-zinc-200">
            Page {currentPage} of {totalPages}
          </span>

          <button
            onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
            disabled={currentPage >= totalPages}
            className="p-1.5 rounded-lg border border-[#27272a] bg-[#141418] hover:bg-[#1b1b22] disabled:opacity-30 disabled:cursor-not-allowed text-zinc-300"
          >
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
};
