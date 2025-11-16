import tkinter as tk
from tkinter import messagebox
import sys
import math
from tkinter import Canvas, Frame, Label, Button
from tkinter.ttk import Style

class RoundedButton(tk.Canvas):
    def __init__(self, parent, width, height, corner_radius, padding, bg, fg, activebackground, text, command, font, **kwargs):
        super().__init__(parent, width=width + 2 * padding, height=height + 2 * padding, highlightthickness=0, bg=parent['bg'], **kwargs)
        self.width = width
        self.height = height
        self.corner_radius = corner_radius
        self.padding = padding
        self.bg = bg
        self.fg = fg
        self.activebackground = activebackground
        self.text = text
        self.command = command
        self.font = font
        
        self.create_rounded_rectangle(padding, padding, width + padding, height + padding, 
                                      corner_radius=corner_radius, fill=bg, outline="")
        self.text_id = self.create_text(width/2 + padding, height/2 + padding, text=text, fill=fg, font=font)
        
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        
    def create_rounded_rectangle(self, x1, y1, x2, y2, corner_radius, **kwargs):
        points = [x1 + corner_radius, y1,
                  x2 - corner_radius, y1,
                  x2, y1 + corner_radius,
                  x2, y2 - corner_radius,
                  x2 - corner_radius, y2,
                  x1 + corner_radius, y2,
                  x1, y2 - corner_radius,
                  x1, y1 + corner_radius]
        return self.create_polygon(points, smooth=True, **kwargs)

    def _on_press(self, event):
        self.itemconfig(1, fill=self.activebackground)
        
    def _on_release(self, event):
        self.itemconfig(1, fill=self.bg)
        if self.command:
            self.command()

class SemaphoreClock:
    def __init__(self, root):
        self.root = root
        self.root.title("Reloj Semáforo Fullscreen")
        
        # --- PANTALLA COMPLETA ---2
        self.root.attributes('-fullscreen', True)
        self.root.configure(bg='white')  # Fondo blanco
        self.root.bind('<Escape>', lambda e: self.exit_app())
        
        # --- ESTADO DEL SISTEMA ---
        self.time_running = False
        self.current_time = 0
        self.initial_time = 0 # Guarda el tiempo inicial para el cálculo de progreso
        self.cycle_count = 0 # No usado para mostrar, pero mantenido por si acaso
        
        # --- TIMINGS POR FASE (para el semáforo LED) ---
        self.green_time = 30 # segundos
        self.yellow_time = 5 # segundos
        self.red_time = 25 # segundos
        
        # Estado LEDs físicos (si están conectados)
        self.led_state = {"red": False, "yellow": False, "green": False}
        self.use_physical_leds = self.detect_physical_leds()
        
        # --- COLORES DEL ARCOÍRIS (para el reloj dinámico) ---
        # Definimos los colores del arcoíris y en qué rango de minutos se aplican.
        # Esto determinará el color del "segmento de tiempo restante".
        # Basado en la imagen:
        # 0-15 (rojo), 15-20 (naranja/amarillo), 20-40 (verde), 40-45 (naranja/amarillo), 45-55 (azul oscuro), 55-60 (azul claro)
        self.rainbow_color_ranges = [
            (0, 15, '#FF0000'),    # Rojo
            (15, 20, '#FFD700'),   # Dorado (Amarillo)
            (20, 40, '#008000'),   # Verde
            (40, 45, '#FFD700'),   # Dorado (Amarillo)
            (45, 55, '#0000CD'),   # Azul Medio
            (55, 60, '#1E90FF')    # Azul Dodger
        ]
        
        # --- CREAR INTERFAZ ---
        self.create_widgets()
        # Llamamos a update_display una vez al inicio para configurar el estado inicial
        self.update_display() 
        
    def detect_physical_leds(self):
        """Detecta LEDs físicos en Raspberry Pi"""
        try:
            import RPi.GPIO as GPIO
            self.GPIO_PINS = {"red": 17, "yellow": 27, "green": 22}
            GPIO.setmode(GPIO.BCM)
            for pin in self.GPIO_PINS.values():
                GPIO.setup(pin, GPIO.OUT)
                GPIO.output(pin, False)
            print("✓ LEDs físicos detectados")
            return True
        except ImportError:
            print("✗ Modo simulación (RPi.GPIO no encontrado)")
            return False
        except Exception as e:
            print(f"✗ Modo simulación (Error al configurar GPIO: {e})")
            return False
    
    def set_physical_led(self, color, state):
        """Controla LEDs físicos"""
        if self.use_physical_leds:
            try:
                import RPi.GPIO as GPIO
                GPIO.output(self.GPIO_PINS[color], state)
            except Exception as e:
                pass
    
    def create_widgets(self):
        # --- FRAME PRINCIPAL ---
        main_frame = tk.Frame(self.root, bg=self.root['bg'])
        main_frame.pack(fill='both', expand=True)
        
        # --- RELOJ ANALÓGICO (Centro) ---
        self.clock_canvas = tk.Canvas(main_frame, width=600, height=600, bg=self.root['bg'], highlightthickness=0)
        self.clock_canvas.place(relx=0.5, rely=0.45, anchor='center')
        self.draw_clock_background() # Dibujar elementos estáticos (borde, números, etc.)
        
        # --- DISPLAY DIGITAL ---
        # Tamaño de fuente reducido a 50
        self.time_label = tk.Label(main_frame, text="00:00", font=('Digital-7 Mono', 50, 'bold'), bg=self.root['bg'], fg='#00AA00')
        self.time_label.place(relx=0.5, rely=0.8, anchor='center')
        
        # --- SEMÁFORO VISUAL (Esquina superior derecha - para simulación) ---
        semaphore_frame = tk.Frame(main_frame, bg='#E0E0E0', bd=2, relief='ridge')
        semaphore_frame.place(relx=0.98, rely=0.02, anchor='ne')
        
        self.semaphore_canvas = tk.Canvas(semaphore_frame, width=80, height=200, bg='#E0E0E0', highlightthickness=0)
        self.semaphore_canvas.pack(padx=5, pady=5)
        
        self.led_visual = {
            "red": self.semaphore_canvas.create_oval(10, 10, 70, 60, fill='#FFAAAA', outline=''),
            "yellow": self.semaphore_canvas.create_oval(10, 75, 70, 125, fill='#FFFFAA', outline=''),
            "green": self.semaphore_canvas.create_oval(10, 140, 70, 190, fill='#AAFFAA', outline='')
        }
        
        # --- CONTADOR DE CICLOS (ELIMINADO VISUALMENTE) ---
        # self.cycles_label = tk.Label(main_frame, text="CICLOS: 0", font=('Arial', 24, 'bold'), bg=self.root['bg'], fg='#333333')
        # self.cycles_label.place(relx=0.02, rely=0.02, anchor='nw')
        
        # --- PANEL DE BOTONES 3x2 ---
        buttons_frame = tk.Frame(main_frame, bg=self.root['bg'])
        buttons_frame.place(relx=0.5, rely=0.92, anchor='center')
        
        btn_width = 120
        btn_height = 40
        btn_corner_radius = 15
        btn_padding = 5
        btn_font = ('Arial', 12, 'bold')
        
        self.btn_1min = RoundedButton(buttons_frame, btn_width, btn_height, btn_corner_radius, btn_padding, bg='#4CAF50', fg='white', activebackground='#66BB6A', text='⏱ 1 MINUTO', command=lambda: self.set_quick_time(60), font=btn_font)
        self.btn_1min.grid(row=0, column=0, padx=5, pady=5)
        
        self.btn_5min = RoundedButton(buttons_frame, btn_width, btn_height, btn_corner_radius, btn_padding, bg='#FF9800', fg='white', activebackground='#FFB74D', text='⏱ 5 MINUTOS', command=lambda: self.set_quick_time(300), font=btn_font)
        self.btn_5min.grid(row=0, column=1, padx=5, pady=5)
        
        self.btn_10min = RoundedButton(buttons_frame, btn_width, btn_height, btn_corner_radius, btn_padding, bg='#F44336', fg='white', activebackground='#EF5350', text='⏱ 10 MINUTOS', command=lambda: self.set_quick_time(600), font=btn_font)
        self.btn_10min.grid(row=0, column=2, padx=5, pady=5)
        
        self.start_btn = RoundedButton(buttons_frame, btn_width, btn_height, btn_corner_radius, btn_padding, bg='#2196F3', fg='white', activebackground='#42A5F5', text='▶ INICIAR', command=self.start_timer, font=btn_font)
        self.start_btn.grid(row=1, column=0, padx=5, pady=5)
        
        self.stop_btn = RoundedButton(buttons_frame, btn_width, btn_height, btn_corner_radius, btn_padding, bg='#9C27B0', fg='white', activebackground='#AB47BC', text='⏸ DETENER', command=self.stop_timer, font=btn_font)
        self.stop_btn.grid(row=1, column=1, padx=5, pady=5)
        
        self.reset_btn = RoundedButton(buttons_frame, btn_width, btn_height, btn_corner_radius, btn_padding, bg='#607D8B', fg='white', activebackground='#78909C', text='⟲ REINICIAR', command=self.reset_timer, font=btn_font)
        self.reset_btn.grid(row=1, column=2, padx=5, pady=5)
        
        # --- BOTÓN SALIR ---
        self.exit_btn = RoundedButton(main_frame, 80, 30, 10, 5, bg='#757575', fg='white', activebackground='#9E9E9E', text='🚪 SALIR', command=self.exit_app, font=('Arial', 12, 'bold'))
        self.exit_btn.place(relx=0.98, rely=0.98, anchor='se')
        
        # Eliminado el label "PRESIONA ESC PARA SALIR DE PANTALLA COMPLETA"
        # tk.Label(main_frame, text="PRESIONA ESC PARA SALIR DE PANTALLA COMPLETA", font=('Arial', 10), bg=self.root['bg'], fg='#666666').place(relx=0.5, rely=0.99, anchor='s')

    def draw_clock_background(self):
        """Dibuja los elementos estáticos del reloj: borde, números, etc."""
        center_x, center_y = 300, 300
        outer_radius = 250
        inner_circle_radius = 50 

        # Círculo exterior (borde)
        self.clock_canvas.create_oval(center_x - outer_radius - 5, center_y - outer_radius - 5, 
                                      center_x + outer_radius + 5, center_y + outer_radius + 5, 
                                      outline='#CCCCCC', width=2)
        self.clock_canvas.create_oval(center_x - outer_radius, center_y - outer_radius, 
                                      center_x + outer_radius, center_y + outer_radius, 
                                      outline='#333333', width=10, tags="outer_border")
        
        # Círculo blanco central
        self.clock_canvas.create_oval(center_x - inner_circle_radius, center_y - inner_circle_radius, 
                                      center_x + inner_circle_radius, center_y + inner_circle_radius, 
                                      fill='white', outline='#333333', width=5, tags="inner_circle")

        # Números y marcas cada 5 minutos
        for i in range(0, 60, 5):
            angle = math.radians(90 - (i * 6)) 
            
            # Línea de marca
            x_inner_mark = center_x + (outer_radius - 40) * math.cos(angle)
            y_inner_mark = center_y - (outer_radius - 40) * math.sin(angle)
            x_outer_mark = center_x + (outer_radius - 10) * math.cos(angle)
            y_outer_mark = center_y - (outer_radius - 10) * math.sin(angle)
            
            self.clock_canvas.create_line(x_inner_mark, y_inner_mark, x_outer_mark, y_outer_mark, 
                                           width=6, capstyle='round', fill='#444444', tags="marks")
            
            # Número
            x_num = center_x + (outer_radius - 70) * math.cos(angle)
            y_num = center_y - (outer_radius - 70) * math.sin(angle)
            
            # Colores de los números (ajustado para que coincida con la imagen)
            num_color = '#222222' 
            for start, end, color in self.rainbow_color_ranges:
                if start <= i < end or (end == 60 and i == 0): # El 0 es 60
                     num_color = color
                     break # Encontramos el color para este rango
            
            self.clock_canvas.create_text(x_num, y_num, text=str(i), font=('Arial', 28, 'bold'), fill=num_color, tags="numbers")

        # El texto "60Min" se ha eliminado según lo solicitado.

    def update_clock_visuals(self):
        """Actualiza el arcoíris dinámico (segmento de tiempo transcurrido) y la manecilla azul (tiempo transcurrido)."""
        self.clock_canvas.delete("dynamic_rainbow_arc") # Borrar el arcoíris anterior
        self.clock_canvas.delete("indicator_hand")      # Borrar la manecilla anterior
        
        if self.initial_time <= 0: # Si no hay tiempo establecido o ya terminó
            return
        
        center_x, center_y = 300, 300
        outer_radius = 250
        
        # El arco ahora se extenderá desde el centro hasta el borde, ocupando el espacio de la manecilla gruesa.
        # Por lo tanto, el bbox debe ser del tamaño del reloj completo.
        bbox_arcs = (center_x - outer_radius, center_y - outer_radius, 
                     center_x + outer_radius, center_y + outer_radius)
        
        # --- Cálculo del tiempo transcurrido ---
        time_elapsed = self.initial_time - self.current_time
        
        # --- Dibujar el segmento de arcoíris dinámico (representa tiempo TOTAL transcurrido) ---
        # Empieza en 90 grados (minuto 0 - arriba) y el extent (longitud) aumenta en sentido horario.
        
        # Calculamos los grados que deben ser cubiertos por el tiempo transcurrido.
        # Queremos que 0 segundos sea arriba, 15 segundos a la derecha, etc.
        # Y que avance en sentido horario.
        
        # Si queremos que represente el tiempo transcurrido en el ciclo actual de 60 segundos
        # (similar a una manecilla de segundos/minutos).
        # Cada segundo son 6 grados.
        # El 0 está en 90 grados (arriba).
        # Para avanzar en sentido horario, los grados deben disminuir desde 90.
        
        # Por ejemplo:
        # 0 segundos -> 90 grados
        # 5 segundos -> (90 - 5*6) = 60 grados
        # 15 segundos -> (90 - 15*6) = 0 grados
        # 30 segundos -> (90 - 30*6) = -90 grados (o 270)
        
        # El ángulo final del segmento estará determinado por el tiempo transcurrido en el ciclo actual de 60 segundos.
        # El "extent" del arco se calcula desde el ángulo inicial (90 grados) hasta el ángulo actual.
        
        # Convertimos el tiempo transcurrido a grados en un dial de 60 unidades.
        # Si initial_time es 600 (10 minutos), time_elapsed podría ser 590, 580, etc.
        # Lo que nos interesa para la posición visual en el dial de 0-60 es (time_elapsed % 60).
        
        # Ejemplo: Si el reloj es de 5 minutos (300 segundos) y llevamos 10 segundos transcurridos.
        # initial_time = 300, current_time = 290
        # time_elapsed = 10
        # degrees_to_cover = 10 * 6 = 60 grados
        # extent = -60 (para sentido horario desde 90)
        
        degrees_to_cover_for_visual_progress = (time_elapsed % 60) * 6
        
        self.clock_canvas.create_arc(bbox_arcs, 
                                      start=90, 
                                      extent=-degrees_to_cover_for_visual_progress, # <-- Extent negativo para horario
                                      fill='#FFFF00', # Amarillo (o el color que desees para el progreso)
                                      outline='', 
                                      width=0,       # No queremos un borde para el "pieslice"
                                      style='pieslice', # Para que sea un segmento desde el centro
                                      tags="dynamic_rainbow_arc")
                                        
    
                                        
    def update_semaphore_visual(self, active_color):
        """Actualiza colores del semáforo visual (en la esquina)"""
        colors_on = {
            "red": "#FF3333", 
            "yellow": "#FFFF33", 
            "green": "#33FF33"
        }
        colors_off = {
            "red": "#FFE0E0", 
            "yellow": "#FFFFE0", 
            "green": "#E0FFE0"
        }
        
        for color, led_id in self.led_visual.items():
            current_fill = self.semaphore_canvas.itemcget(led_id, "fill")
            target_fill = colors_on[color] if color == active_color else colors_off[color]
            
            if current_fill != target_fill:
                self.semaphore_canvas.itemconfig(led_id, fill=target_fill)
                self.led_state[color] = (color == active_color)
                self.set_physical_led(color, (color == active_color))
    
    def get_current_phase(self):
        """Determina fase actual del semáforo (para LEDs físicos/visual)"""
        cycle_time = self.green_time + self.yellow_time + self.red_time
        if cycle_time == 0 or self.current_time == 0:
            return None, 0
        
        # El tiempo transcurrido desde el inicio del contador
        time_elapsed_total = self.initial_time - self.current_time
        position_in_cycle = time_elapsed_total % cycle_time
        
        remaining_in_phase = 0
        current_phase = None

        if position_in_cycle < self.green_time:
            current_phase = "green"
            remaining_in_phase = self.green_time - position_in_cycle
        elif position_in_cycle < self.green_time + self.yellow_time:
            current_phase = "yellow"
            remaining_in_phase = (self.green_time + self.yellow_time) - position_in_cycle
        else:
            current_phase = "red"
            remaining_in_phase = cycle_time - position_in_cycle
            
        return current_phase, remaining_in_phase
    
    def update_display(self):
        """Actualiza todos los displays y el reloj"""
        if self.time_running and self.current_time > 0:
            self.current_time -= 1
            
            # El conteo de ciclos se mantiene internamente pero no se muestra
            # cycle_time = self.green_time + self.yellow_time + self.red_time
            # if self.current_time > 0 and (self.initial_time - self.current_time) % cycle_time == 0:
            #      self.cycle_count += 1
            #      self.cycles_label.config(text=f"CICLOS: {self.cycle_count}")
            
            phase, _ = self.get_current_phase()
            self.update_semaphore_visual(phase)
            self.update_clock_visuals() # Actualizar tanto el arcoíris como la manecilla
            
            self.root.after(1000, self.update_display)
        
        elif self.current_time == 0 and self.time_running:
            self.stop_timer()
            self.update_semaphore_visual(None) # Apagar semáforo al finalizar
            self.update_clock_visuals() # Mostrar el reloj en estado final (vacío)
            messagebox.showinfo("Finalizado", "¡Tiempo completado!")
            return
        
        minutes = self.current_time // 60
        seconds = self.current_time % 60
        time_str = f"{minutes:02d}:{seconds:02d}"
        self.time_label.config(text=time_str)
        
    def set_quick_time(self, seconds):
        """Establece tiempo rápido y comienza automáticamente"""
        if not self.time_running:
            self.reset_timer_state() # Resetear el estado interno
            self.current_time = seconds
            self.initial_time = seconds 
            self.cycle_count = 0
            # self.cycles_label.config(text=f"CICLOS: {self.cycle_count}") # Eliminado
            
            minutes = self.current_time // 60
            seconds_disp = self.current_time % 60
            self.time_label.config(text=f"{minutes:02d}:{seconds_disp:02d}")
            
            self.update_clock_visuals() # Dibujar el arcoíris y manecilla en posición inicial
            phase, _ = self.get_current_phase()
            self.update_semaphore_visual(phase)
            
            self.start_timer()
    
    def start_timer(self):
        """Inicia el temporizador"""
        if not self.time_running:
            if self.current_time == 0:
                self.current_time = self.green_time + self.yellow_time + self.red_time # Tiempo por defecto si no hay
                self.initial_time = self.current_time
            
            self.time_running = True
            # Desactivar botones de tiempo rápido y reiniciar
            self.btn_1min.itemconfig(1, fill="#BDBDBD")
            self.btn_1min.unbind("<ButtonPress-1>")
            self.btn_1min.unbind("<ButtonRelease-1>")

            self.btn_5min.itemconfig(1, fill="#BDBDBD")
            self.btn_5min.unbind("<ButtonPress-1>")
            self.btn_5min.unbind("<ButtonRelease-1>")

            self.btn_10min.itemconfig(1, fill="#BDBDBD")
            self.btn_10min.unbind("<ButtonPress-1>")
            self.btn_10min.unbind("<ButtonRelease-1>")

            self.reset_btn.itemconfig(1, fill="#BDBDBD")
            self.reset_btn.unbind("<ButtonPress-1>")
            self.reset_btn.unbind("<ButtonRelease-1>")

            self.start_btn.itemconfig(1, fill="#BDBDBD")
            self.start_btn.unbind("<ButtonPress-1>")
            self.start_btn.unbind("<ButtonRelease-1>")

            # Activar botón de detener
            self.stop_btn.itemconfig(1, fill="#9C27B0")
            self.stop_btn.bind("<ButtonPress-1>", self.stop_btn._on_press)
            self.stop_btn.bind("<ButtonRelease-1>", self.stop_btn._on_release)
            
            self.update_display()
    
    def stop_timer(self):
        """Detiene el temporizador"""
        self.time_running = False
        # Activar botones de tiempo rápido y reiniciar
        self.btn_1min.itemconfig(1, fill="#4CAF50")
        self.btn_1min.bind("<ButtonPress-1>", self.btn_1min._on_press)
        self.btn_1min.bind("<ButtonRelease-1>", self.btn_1min._on_release)

        self.btn_5min.itemconfig(1, fill="#FF9800")
        self.btn_5min.bind("<ButtonPress-1>", self.btn_5min._on_press)
        self.btn_5min.bind("<ButtonRelease-1>", self.btn_5min._on_release)

        self.btn_10min.itemconfig(1, fill="#F44336")
        self.btn_10min.bind("<ButtonPress-1>", self.btn_10min._on_press)
        self.btn_10min.bind("<ButtonRelease-1>", self.btn_10min._on_release)

        self.reset_btn.itemconfig(1, fill="#607D8B")
        self.reset_btn.bind("<ButtonPress-1>", self.reset_btn._on_press)
        self.reset_btn.bind("<ButtonRelease-1>", self.reset_btn._on_release)

        self.start_btn.itemconfig(1, fill="#2196F3")
        self.start_btn.bind("<ButtonPress-1>", self.start_btn._on_press)
        self.start_btn.bind("<ButtonRelease-1>", self.start_btn._on_release)

        # Desactivar botón de detener
        self.stop_btn.itemconfig(1, fill="#BDBDBD")
        self.stop_btn.unbind("<ButtonPress-1>")
        self.stop_btn.unbind("<ButtonRelease-1>")
    
    def reset_timer_state(self):
        """Resetea el estado interno del temporizador y actualiza visuales a estado inicial"""
        self.stop_timer()
        self.current_time = 0
        self.initial_time = 0
        self.cycle_count = 0
        # self.cycles_label.config(text="CICLOS: 0") # Eliminado
        self.update_display() 
        self.update_semaphore_visual(None) # Apagar todos los LEDs del semáforo
        self.update_clock_visuals() # Asegura que el arcoíris se vacíe al reiniciar
        
    def reset_timer(self):
        """Reinicia todo el sistema (llamando a reset_timer_state)"""
        self.reset_timer_state()
    
    def exit_app(self):
        """Cierra la aplicación"""
        if messagebox.askyesno("Salir", "¿Deseas cerrar la aplicación?"):
            try:
                import RPi.GPIO as GPIO
                GPIO.cleanup()
            except ImportError:
                pass
            except Exception as e:
                print(f"Error al limpiar GPIO: {e}")
            self.root.destroy()

def main():
    try:
        import tkinter as tk
    except ImportError:
        print("Error: Tkinter no está instalado")
        sys.exit(1)
    
    root = tk.Tk()
    root.configure(bg='white')
    app = SemaphoreClock(root)
    
    def on_closing():
        try:
            import RPi.GPIO as GPIO
            GPIO.cleanup()
        except ImportError:
            pass
        except Exception as e:
            print(f"Error al limpiar GPIO en cierre: {e}")
        root.destroy()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()

if __name__ == "__main__":
    main()