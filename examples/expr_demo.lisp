(defun fact (n)
  (if (= n 0) 1 (* n (fact (- n 1)))))

(setq x 1)
(print-str (if (= 1 x) "T" "F"))
(print-char 32)

(setq x (if (= 1 x) 2 3))
(print-int x)
(print-char 32)

(setq acc
  (loop ((i 0) (s 0))
    (if (< i 5)
        (recur (+ i 1) (+ s i))
        s)))
(print-int acc)
(print-char 32)

(print-int (setq z 13))
(print-char 32)

(setq p 0)
(print-int (if p 1 2))
(print-char 32)

(print-int (+ 1 2 3 4 5))
(print-char 32)

(print-int (fact 5))
(print-char 32)

(setq total 0)
(for i 1 6 (setq total (+ total (* i i))))
(print-int total)
(print-char 10)
