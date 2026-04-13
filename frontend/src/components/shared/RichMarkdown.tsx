import Markdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { Phase } from '../../types';

interface Props {
  content: string;
  phase?: Phase;
}

export default function RichMarkdown({ content }: Props) {
  return (
    <div className="prose prose-invert prose-sm max-w-none
      prose-headings:text-white prose-headings:font-bold
      prose-p:text-gray-300 prose-li:text-gray-300
      prose-strong:text-white prose-a:text-blue-400
      prose-table:text-sm prose-th:text-gray-200 prose-td:text-gray-300
      prose-th:bg-gray-800 prose-th:px-3 prose-th:py-2
      prose-td:px-3 prose-td:py-2 prose-td:border-gray-700
      prose-tr:border-gray-700">
      <Markdown remarkPlugins={[remarkGfm]}>{content}</Markdown>
    </div>
  );
}
