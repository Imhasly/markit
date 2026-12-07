from tkinter import messagebox

from studio.desktop import TITLE, main

try:
    main()
except Exception as error:
    messagebox.showerror(TITLE, str(error))
