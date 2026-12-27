USE `synthetic`;
CREATE TABLE `p` (`email` varchar(255) COLLATE utf8mb4_general_ci, PRIMARY KEY (`email`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE `c` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci, CONSTRAINT `fk` FOREIGN KEY (`email`) REFERENCES `ghost` (`email`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `p` VALUES ('a@example.test');
INSERT INTO `c` VALUES (1,'a@example.test');
