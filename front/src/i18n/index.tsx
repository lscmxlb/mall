import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { List, Popup } from 'antd-mobile';
import { h5Api } from '../api/client';

export interface I18nLanguage {
  id: number;
  code: string;
  name: string;
  is_default: boolean;
  is_active: boolean;
  sort_order: number;
}

type Messages = Record<string, string>;

interface I18nContextValue {
  locale: string;
  languages: I18nLanguage[];
  t: (source: string, vars?: Record<string, string | number>) => string;
  setLocale: (locale: string) => void;
}

const STORAGE_KEY = 'mall_h5_locale';
const TRANSLATE_ATTRS = ['placeholder', 'title', 'aria-label', 'alt'];
const SKIP_SELECTOR = 'script,style,noscript,textarea,code,pre,[contenteditable="true"],[data-i18n-ignore]';

const I18nContext = createContext<I18nContextValue>({
  locale: '',
  languages: [],
  t: (source) => source,
  setLocale: () => undefined,
});

export const useI18n = () => useContext(I18nContext);

interface TextRecord {
  original: string;
  applied?: string;
}

interface AttrRecord {
  original: string;
  applied?: string;
}

const textRecords = new WeakMap<Text, TextRecord>();
const attrRecords = new WeakMap<Element, Record<string, AttrRecord>>();
const trackedTextNodes = new Set<Text>();
const trackedAttrElements = new Set<Element>();

function shouldSkip(node: Node): boolean {
  const element = node.nodeType === Node.TEXT_NODE ? node.parentElement : (node as Element);
  if (!element || typeof element.closest !== 'function') return true;
  return Boolean(element.closest(SKIP_SELECTOR));
}

function translateValue(value: string, messages: Messages): string {
  const source = value.trim();
  if (!source) return value;
  let target = messages[source];
  if (target === undefined) {
    const compact = source.replace(/([\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])/g, '$1');
    if (compact !== source) target = messages[compact];
  }
  if (target === undefined || target === source) return value;
  const index = value.indexOf(source);
  if (index < 0) return value;
  return `${value.slice(0, index)}${target}${value.slice(index + source.length)}`;
}

function translateTextNode(node: Text, messages: Messages): void {
  if (!node.isConnected || shouldSkip(node)) return;
  const current = node.nodeValue ?? '';
  let record = textRecords.get(node);
  if (!record) {
    record = { original: current };
    textRecords.set(node, record);
    trackedTextNodes.add(node);
  } else if (record.applied !== undefined && current !== record.applied) {
    record = { original: current };
    textRecords.set(node, record);
  }
  const next = translateValue(record.original, messages);
  record.applied = next;
  if (current !== next) node.nodeValue = next;
}

function translateAttributes(element: Element, messages: Messages): void {
  if (!element.isConnected || shouldSkip(element)) return;
  let records = attrRecords.get(element);
  if (!records) {
    records = {};
    attrRecords.set(element, records);
  }
  let touched = false;
  for (const attr of TRANSLATE_ATTRS) {
    if (!element.hasAttribute(attr)) continue;
    const current = element.getAttribute(attr) ?? '';
    let record = records[attr];
    if (!record) {
      record = { original: current };
      records[attr] = record;
    } else if (record.applied !== undefined && current !== record.applied) {
      record = { original: current };
      records[attr] = record;
    }
    touched = true;
    const next = translateValue(record.original, messages);
    record.applied = next;
    if (current !== next) element.setAttribute(attr, next);
  }
  if (touched) trackedAttrElements.add(element);
}

function walk(root: Node, messages: Messages): void {
  if (root.nodeType === Node.TEXT_NODE) {
    translateTextNode(root as Text, messages);
    return;
  }
  if (root.nodeType !== Node.ELEMENT_NODE) return;
  translateAttributes(root as Element, messages);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let node = walker.nextNode();
  while (node) {
    translateTextNode(node as Text, messages);
    node = walker.nextNode();
  }
  (root as Element).querySelectorAll(TRANSLATE_ATTRS.map((attr) => `[${attr}]`).join(',')).forEach((element: Element) => {
    translateAttributes(element, messages);
  });
}

function applyTracked(messages: Messages): void {
  trackedTextNodes.forEach((node) => {
    if (node.isConnected) translateTextNode(node, messages);
    else trackedTextNodes.delete(node);
  });
  trackedAttrElements.forEach((element) => {
    if (element.isConnected) translateAttributes(element, messages);
    else trackedAttrElements.delete(element);
  });
}

export const I18nProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [languages, setLanguages] = useState<I18nLanguage[]>([]);
  const [locale, setLocaleState] = useState<string>(() => localStorage.getItem(STORAGE_KEY) || '');
  const [messages, setMessages] = useState<Messages>({});
  const [messagesLocale, setMessagesLocale] = useState('');
  const messagesRef = useRef<Messages>({});
  messagesRef.current = messages;

  useEffect(() => {
    let cancelled = false;
    h5Api.get('/api/i18n/languages/')
      .then((res: any) => {
        if (cancelled) return;
        const list: I18nLanguage[] = res?.results || [];
        setLanguages(list);
        setLocaleState((current) => {
          const stored = current || localStorage.getItem(STORAGE_KEY) || '';
          const valid = list.find((item) => item.code === stored)
            || list.find((item) => item.is_default)
            || list[0];
          return valid ? valid.code : current;
        });
      })
      .catch(() => undefined);
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!locale) return;
    let cancelled = false;
    h5Api.get(`/api/i18n/messages/${encodeURIComponent(locale)}/`)
      .then((res: any) => {
        if (cancelled) return;
        setMessages(res?.messages || {});
        setMessagesLocale(locale);
      })
      .catch(() => {
        if (cancelled) return;
        setMessages({});
        setMessagesLocale(locale);
      });
    return () => { cancelled = true; };
  }, [locale]);

  useEffect(() => {
    if (!locale) return undefined;
    localStorage.setItem(STORAGE_KEY, locale);
    document.documentElement.lang = locale;
    const activeMessages = messagesLocale === locale ? messages : {};
    walk(document.body, activeMessages);
    applyTracked(activeMessages);

    const observer = new MutationObserver((mutations) => {
      const active = messagesLocale === locale ? messagesRef.current : {};
      mutations.forEach((mutation) => {
        if (mutation.type === 'characterData') {
          translateTextNode(mutation.target as Text, active);
        } else if (mutation.type === 'childList') {
          mutation.addedNodes.forEach((node) => walk(node, active));
        } else if (mutation.type === 'attributes' && mutation.attributeName) {
          translateAttributes(mutation.target as Element, active);
        }
      });
    });
    observer.observe(document.body, {
      subtree: true,
      childList: true,
      characterData: true,
      attributes: true,
      attributeFilter: TRANSLATE_ATTRS,
    });
    return () => observer.disconnect();
  }, [locale, messages, messagesLocale]);

  const setLocale = useCallback((next: string) => {
    setLocaleState(next);
  }, []);

  const t = useCallback((source: string, vars?: Record<string, string | number>) => {
    const target = messages[source] ?? source;
    if (!vars) return target;
    return Object.entries(vars).reduce(
      (text, [key, value]) => text.replace(new RegExp(`\\{${key}\\}`, 'g'), String(value)),
      target,
    );
  }, [messages]);

  const value = useMemo<I18nContextValue>(
    () => ({ locale, languages, t, setLocale }),
    [locale, languages, t, setLocale],
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
};

export const LanguageSwitcher: React.FC = () => {
  const { locale, languages, setLocale } = useI18n();
  const [open, setOpen] = useState(false);
  const current = languages.find((language) => language.code === locale);
  if (languages.length < 2) return null;

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        style={{
          position: 'fixed', right: 12, bottom: 88, zIndex: 1000,
          border: '1px solid rgba(0,0,0,0.08)', borderRadius: 18,
          background: 'rgba(255,255,255,0.95)', color: '#333',
          padding: '6px 12px', fontSize: 12, boxShadow: '0 2px 8px rgba(0,0,0,0.12)',
        }}
      >
        🌐 {current?.name || locale}
      </button>
      <Popup
        visible={open}
        onMaskClick={() => setOpen(false)}
        bodyStyle={{ borderTopLeftRadius: 12, borderTopRightRadius: 12, maxHeight: '60vh', overflowY: 'auto' }}
      >
        <div style={{ padding: 16 }}>
          <div style={{ fontSize: 16, fontWeight: 600, marginBottom: 8 }}>语言 / Language</div>
          <List>
            {languages.map((language) => (
              <List.Item
                key={language.code}
                onClick={() => { setLocale(language.code); setOpen(false); }}
                extra={language.code === locale ? '✓' : null}
              >
                {language.name}
              </List.Item>
            ))}
          </List>
        </div>
      </Popup>
    </>
  );
};
