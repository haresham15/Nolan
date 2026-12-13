/**
 * Direct BYOK Multimodal Page Inspector (@google/genai)
 * Sends the PII-scrubbed pruned DOM bundle + compressed JPEG viewport screenshot straight from
 * the user's browser to Gemini (zero intermediary SaaS relay) and returns structured analysis
 * + `data-nolan-id` amber highlight targets.
 */
import { GoogleGenAI, Type } from "@google/genai";
import type { PrunedPageBundle } from "../content/domPruner";

export interface PageHighlightRecommendation {
  nolanId: string;
  label: string;
  reason: string;
}

export interface PageInspectionResult {
  summary: string;
  markdownAnalysis: string;
  highlights: PageHighlightRecommendation[];
}

export async function inspectPageWithGemini(params: {
  apiKey: string;
  query: string;
  bundle: PrunedPageBundle;
  screenshotJpegB64?: string | null;
}): Promise<PageInspectionResult> {
  if (params.bundle.blocked) {
    return {
      summary: params.bundle.blockedReason || "Page inspection blocked by privacy policy.",
      markdownAnalysis: params.bundle.blockedReason || "Domain is blacklisted for privacy protection.",
      highlights: [],
    };
  }

  const ai = new GoogleGenAI({ apiKey: params.apiKey });

  const domPayload = JSON.stringify({
    url: params.bundle.url,
    title: params.bundle.title,
    selection: params.bundle.selection,
    tables: params.bundle.tables.slice(0, 5),
    elements: params.bundle.elements.slice(0, 80),
    outline: params.bundle.textOutline.slice(0, 5000),
  });

  const parts: Array<{ text: string } | { inlineData: { mimeType: string; data: string } }> = [
    {
      text:
        `You are Nolan, an expert browser inspector inside Dia. Analyze the active tab for the user's request.\n` +
        `User Request: ${params.query}\n` +
        `Pruned DOM Context (JSON):\n${domPayload}\n` +
        `Return JSON with: concise spoken summary (<40 words), markdownAnalysis, and up to 5 highlights referencing exact nolanId values from elements[].`,
    },
  ];

  if (params.screenshotJpegB64) {
    parts.push({
      inlineData: {
        mimeType: "image/jpeg",
        data: params.screenshotJpegB64,
      },
    });
  }

  const response = await ai.models.generateContent({
    model: "gemini-2.5-flash",
    contents: [{ role: "user", parts }],
    config: {
      responseMimeType: "application/json",
      responseSchema: {
        type: Type.OBJECT,
        properties: {
          summary: { type: Type.STRING },
          markdownAnalysis: { type: Type.STRING },
          highlights: {
            type: Type.ARRAY,
            items: {
              type: Type.OBJECT,
              properties: {
                nolanId: { type: Type.STRING },
                label: { type: Type.STRING },
                reason: { type: Type.STRING },
              },
              required: ["nolanId", "label", "reason"],
            },
          },
        },
        required: ["summary", "markdownAnalysis", "highlights"],
      },
    },
  });

  const rawText = response.text || "{}";
  try {
    const parsed = JSON.parse(rawText);
    return {
      summary: String(parsed.summary || "Inspection complete."),
      markdownAnalysis: String(parsed.markdownAnalysis || parsed.summary || ""),
      highlights: Array.isArray(parsed.highlights) ? parsed.highlights : [],
    };
  } catch {
    return {
      summary: "Inspection complete.",
      markdownAnalysis: rawText,
      highlights: [],
    };
  }
}
