import type { Phase } from '../types';

export interface PhaseMetadata {
    key: Phase;
    label: string;
    description: string;
    icon: string;
    accentClass: string;
    bgAccentClass: string;
    placeholder: string;
    chips: string[];
}

export const PHASE_CONFIG: Record<Phase, PhaseMetadata> = {
    define: {
        key: 'define',
        label: 'Define Comparison',
        description: 'Specify what you want to compare — category, vendors, priorities.',
        icon: '\uD83D\uDD0D',
        accentClass: 'text-phase-define',
        bgAccentClass: 'bg-phase-define',
        placeholder: 'e.g. "Compare Dell, Lenovo, and HP laptops for field service"',
        chips: [],
    },
    intelligence: {
        key: 'intelligence',
        label: 'Gather Intelligence',
        description: 'Researching vendor specs, pricing, and reviews.',
        icon: '\uD83C\uDF10',
        accentClass: 'text-phase-intelligence',
        bgAccentClass: 'bg-phase-intelligence',
        placeholder: 'e.g. "Add another vendor" or "Tell me more about Dell"',
        chips: ['Add vendor', 'Compare specs', 'Show pricing'],
    },
    scoring: {
        key: 'scoring',
        label: 'Score & Compare',
        description: 'Weighted scoring across your evaluation criteria.',
        icon: '\uD83D\uDCCA',
        accentClass: 'text-phase-scoring',
        bgAccentClass: 'bg-phase-scoring',
        placeholder: 'e.g. "Increase weight for cost" or "Adjust durability score"',
        chips: ['Show breakdown', 'Adjust weights', 'Explain scores'],
    },
    review: {
        key: 'review',
        label: 'Review Analysis',
        description: 'Review the complete comparison before generating the report.',
        icon: '\uD83D\uDCCB',
        accentClass: 'text-phase-review',
        bgAccentClass: 'bg-phase-review',
        placeholder: 'e.g. "Approve" or "Change the scoring criteria"',
        chips: ['Approve report', 'Review details', 'Modify criteria'],
    },
    generation: {
        key: 'generation',
        label: 'Export Report',
        description: 'Generate the final comparison PowerPoint report.',
        icon: '\uD83D\uDCC4',
        accentClass: 'text-phase-generation',
        bgAccentClass: 'bg-phase-generation',
        placeholder: 'e.g. "Generate the report"',
        chips: ['Generate report'],
    },
    complete: {
        key: 'complete',
        label: 'Report Complete',
        description: 'Your vendor comparison report is ready for download.',
        icon: '\u2705',
        accentClass: 'text-phase-complete',
        bgAccentClass: 'bg-phase-complete',
        placeholder: 'Type "restart" to begin a new comparison',
        chips: [],
    },
};
