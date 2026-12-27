USE `synthetic`;
CREATE TABLE `t` (`id` int, `name` varchar(100) COLLATE utf8mb4_bin, `note` text COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'abc\0defgh',X'7878616263'),(2,'Someone Else',X'64656667687979');
