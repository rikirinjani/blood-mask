USE `synthetic`;
CREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci, `upper_email` varchar(255) GENERATED ALWAYS AS (UPPER(`email`)) STORED) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` (`id`,`email`) VALUES (1,'zed@example.test');
