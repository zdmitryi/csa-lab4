(defun sq (x)
  (* x x))

(setq total
  (loop ((i 1) (s 0))
    (if (<= i 100)
        (recur (+ i 1) (+ s (sq i)))
        s)))

(print-int total)
(print-char 10)
