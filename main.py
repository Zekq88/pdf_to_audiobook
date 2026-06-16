import asyncio
import threading
import re
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from tkinter import (
    Tk, Label, Button, Listbox, filedialog, END,
    Scrollbar, RIGHT, Y, LEFT, BOTH, StringVar,
    Frame, Radiobutton, Entry
)
from tkinter import messagebox

import fitz
import edge_tts
import pyttsx3


SWEDISH_EDGE_VOICE = "sv-SE-SofieNeural"
ENGLISH_EDGE_VOICE = "en-US-AriaNeural"


def clean_filename(name: str) -> str:
    name = re.sub(r"[^\w\s.-]", "", name)
    name = re.sub(r"\s+", "_", name.strip())
    return name[:80] or "pdf"


def clean_text_for_tts(text: str) -> str:
    # Fix words split across two lines in PDFs:
    # "predic-\ntive" becomes "predictive"
    # Normal hyphenated words like "high-level" are preserved.
    text = re.sub(
        r"([A-Za-zÅÄÖåäö]+)-\s*\n\s*([A-Za-zÅÄÖåäö]+)",
        r"\1\2",
        text
    )

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    cleaned_parts = []
    sentence_endings = (".", "!", "?", ":", ";")

    for line in lines:
        if not cleaned_parts:
            cleaned_parts.append(line)
            continue

        previous = cleaned_parts[-1]

        if previous.endswith(sentence_endings):
            cleaned_parts.append(line)
        else:
            cleaned_parts[-1] = previous + " " + line

    cleaned_text = " ".join(cleaned_parts)
    cleaned_text = re.sub(r"\s+", " ", cleaned_text)

    return cleaned_text.strip()


class PdfAudioApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF Audio Generator")
        self.root.geometry("850x700")

        self.selected_pdf = None
        self.language = StringVar(value="en")
        self.voice_mode = StringVar(value="edge")
        self.thread_count = StringVar(value="3")
        self.status_text = StringVar(value="Välj PDF")

        Label(root, text="PDF → AudioBook", font=("Arial", 18)).pack(pady=10)

        Button(root, text="Välj PDF", command=self.choose_pdf).pack(pady=5)

        self.pdf_label = Label(root, text="Ingen PDF vald", wraplength=800)
        self.pdf_label.pack(pady=5)

        Label(root, text="Språk").pack(pady=(10, 0))
        Radiobutton(root, text="Svenska", variable=self.language, value="sv").pack()
        Radiobutton(root, text="English", variable=self.language, value="en").pack()

        Label(root, text="Röstläge").pack(pady=(10, 0))
        Radiobutton(root, text="Bra röst (Edge Neural, långsammare)", variable=self.voice_mode, value="edge").pack()
        Radiobutton(root, text="Snabb röst (lokal Windows-röst, snabbare)", variable=self.voice_mode, value="local").pack()

        Label(root, text="Antal trådar för Edge-röst").pack(pady=(10, 0))

        thread_frame = Frame(root)
        thread_frame.pack()

        for i, value in enumerate(["1", "5", "10", "25", "50", "100"]):
            Radiobutton(
                thread_frame,
                text=f"{value} trådar",
                variable=self.thread_count,
                value=value
            ).grid(row=0, column=i, padx=10)

        page_frame = Frame(root)
        page_frame.pack(pady=10)

        Label(page_frame, text="Startsida:").grid(row=0, column=0, padx=5)
        self.start_page_entry = Entry(page_frame, width=8)
        self.start_page_entry.insert(0, "1")
        self.start_page_entry.grid(row=0, column=1, padx=5)

        Label(page_frame, text="Slutsida:").grid(row=0, column=2, padx=5)
        self.end_page_entry = Entry(page_frame, width=8)
        self.end_page_entry.grid(row=0, column=3, padx=5)

        Button(root, text="Skapa MP3 per sida", command=self.start_generation).pack(pady=10)

        Label(root, textvariable=self.status_text).pack(pady=5)

        frame = Frame(root)
        frame.pack(fill=BOTH, expand=True, padx=20, pady=10)

        scrollbar = Scrollbar(frame)
        scrollbar.pack(side=RIGHT, fill=Y)

        self.file_list = Listbox(frame, yscrollcommand=scrollbar.set)
        self.file_list.pack(side=LEFT, fill=BOTH, expand=True)

        scrollbar.config(command=self.file_list.yview)

    def choose_pdf(self):
        file_path = filedialog.askopenfilename(
            title="Välj PDF",
            filetypes=[("PDF Files", "*.pdf")]
        )

        if file_path:
            self.selected_pdf = Path(file_path)
            self.pdf_label.config(text=str(self.selected_pdf))
            self.status_text.set("PDF vald.")
            self.file_list.delete(0, END)

            try:
                doc = fitz.open(self.selected_pdf)
                self.end_page_entry.delete(0, END)
                self.end_page_entry.insert(0, str(len(doc)))
                doc.close()
            except Exception:
                pass

    def start_generation(self):
        if not self.selected_pdf:
            messagebox.showwarning("PDF saknas", "Välj en PDF först.")
            return

        threading.Thread(target=self.generate_audio, daemon=True).start()

    async def generate_edge_mp3(self, text: str, output_path: Path, voice: str):
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice
        )
        await communicate.save(str(output_path))

    def generate_local_mp3(self, text: str, output_path: Path):
        engine = pyttsx3.init()
        engine.setProperty("rate", 155)
        engine.save_to_file(text, str(output_path))
        engine.runAndWait()

    def get_page_range(self, total_pages: int):
        try:
            start_page = int(self.start_page_entry.get())
            end_page = int(self.end_page_entry.get())
        except ValueError:
            raise ValueError("Startsida och slutsida måste vara siffror.")

        start_page = max(1, start_page)
        end_page = min(total_pages, end_page)

        if start_page > end_page:
            raise ValueError("Startsida kan inte vara större än slutsida.")

        return start_page, end_page

    def safe_status(self, text: str):
        self.root.after(0, lambda: self.status_text.set(text))

    def safe_list_insert(self, text: str):
        self.root.after(0, lambda: self.file_list.insert(END, text))

    def process_edge_page(self, pdf_path, page_number, output_file, voice):
        max_attempts = 5
        wait_seconds = 30

        for attempt in range(1, max_attempts + 1):
            try:
                document = fitz.open(pdf_path)

                try:
                    page = document[page_number - 1]
                    text = clean_text_for_tts(page.get_text())

                    if not text:
                        return None

                    if output_file.exists():
                        return output_file

                    asyncio.run(
                        self.generate_edge_mp3(
                            text=text,
                            output_path=output_file,
                            voice=voice
                        )
                    )

                    return output_file

                finally:
                    document.close()

            except Exception as ex:
                self.safe_status(
                    f"Sida {page_number} misslyckades, försök {attempt}/{max_attempts}"
                )

                if output_file.exists():
                    try:
                        output_file.unlink()
                    except Exception:
                        pass

                if attempt < max_attempts:
                    time.sleep(wait_seconds)
                else:
                    return f"FAILED: page {page_number} - {ex}"

    def generate_audio(self):
        try:
            self.root.after(0, lambda: self.file_list.delete(0, END))

            pdf_name = clean_filename(self.selected_pdf.stem)
            output_folder = Path.cwd() / "audio" / pdf_name
            output_folder.mkdir(parents=True, exist_ok=True)

            document = fitz.open(self.selected_pdf)
            total_pages = len(document)
            padding = len(str(total_pages))

            start_page, end_page = self.get_page_range(total_pages)

            edge_voice = (
                SWEDISH_EDGE_VOICE
                if self.language.get() == "sv"
                else ENGLISH_EDGE_VOICE
            )

            mode = self.voice_mode.get()

            if mode == "edge":
                workers = int(self.thread_count.get())
                self.safe_status(f"Startar Edge TTS med {workers} trådar...")

                futures = []

                with ThreadPoolExecutor(max_workers=workers) as executor:
                    for page_number in range(start_page, end_page + 1):
                        output_file = output_folder / f"page_{page_number:0{padding}d}.mp3"

                        futures.append(
                            executor.submit(
                                self.process_edge_page,
                                self.selected_pdf,
                                page_number,
                                output_file,
                                edge_voice
                            )
                        )

                    completed = 0
                    total = len(futures)

                    for future in as_completed(futures):
                        completed += 1
                        result = future.result()

                        self.safe_status(f"Klart {completed}/{total} sidor...")

                        if result:
                            self.safe_list_insert(str(result))

            else:
                self.safe_status("Startar lokal röst...")

                for page_number in range(start_page, end_page + 1):
                    page = document[page_number - 1]
                    text = clean_text_for_tts(page.get_text())

                    if not text:
                        continue

                    output_file = output_folder / f"page_{page_number:0{padding}d}.mp3"

                    self.safe_status(
                        f"Skapar sida {page_number}/{end_page} lokalt..."
                    )

                    if output_file.exists():
                        self.safe_list_insert(str(output_file))
                        continue

                    self.generate_local_mp3(text, output_file)
                    self.safe_list_insert(str(output_file))

            document.close()

            self.safe_status(
                f"Klar! Sidor {start_page}-{end_page} sparade i {output_folder}"
            )

            self.root.after(
                0,
                lambda: messagebox.showinfo(
                    "Klart",
                    f"Ljudfiler sparade i:\n{output_folder}"
                )
            )

        except Exception as ex:
            self.root.after(
                0,
                lambda: messagebox.showerror("Fel", str(ex))
            )
            self.safe_status("Fel uppstod.")


if __name__ == "__main__":
    root = Tk()
    app = PdfAudioApp(root)
    root.mainloop()